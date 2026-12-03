import logging

from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import serializers
from django.db import transaction

from accounts.models import TelegramUser
from communication.models import Chat, ChatMembership
from bot_management.models import Bot, BotRuntimeStatus, PluginDefinition, PluginState, ServiceDefinition
from bot_templates.models import TemplatePack

log = logging.getLogger(__name__)


def compare_plugin_contracts(expected, actual):
    errors = []
    expected_names = set(expected)
    actual_names = set(actual)
    for name in sorted(expected_names - actual_names):
        errors.append({"type": "missing_plugin", "plugin": name, "expected": expected[name]})
    for name in sorted(actual_names - expected_names):
        errors.append({"type": "unexpected_plugin", "plugin": name, "actual": actual[name]})

    for name in sorted(expected_names & actual_names):
        expected_contract = expected[name]
        actual_contract = actual[name]
        if not isinstance(actual_contract, dict):
            errors.append({"type": "invalid_contract", "plugin": name})
            continue
        expected_config = expected_contract.get("config", expected_contract)
        actual_config = actual_contract.get("config", actual_contract)
        if not isinstance(actual_config, dict) or not isinstance(actual_config.get("fields", {}), dict):
            errors.append({"type": "invalid_contract", "plugin": name})
            continue
        expected_fields = expected_config.get("fields", {})
        actual_fields = actual_config.get("fields", {})
        for field in sorted(set(expected_fields) - set(actual_fields)):
            errors.append({"type": "missing_field", "plugin": name, "field": field, "expected": expected_fields[field]})
        for field in sorted(set(actual_fields) - set(expected_fields)):
            errors.append({"type": "unexpected_field", "plugin": name, "field": field, "actual": actual_fields[field]})
        for field in sorted(set(expected_fields) & set(actual_fields)):
            if expected_fields[field] != actual_fields[field]:
                errors.append({
                    "type": "field_contract_mismatch",
                    "plugin": name,
                    "field": field,
                    "expected": expected_fields[field],
                    "actual": actual_fields[field],
                })
        if expected_config.get("additional_fields", True) != actual_config.get("additional_fields", True):
            errors.append({
                "type": "additional_fields_mismatch",
                "plugin": name,
                "expected": expected_config.get("additional_fields", True),
                "actual": actual_config.get("additional_fields", True),
            })
        for key in ("required_services", "actions"):
            if key in expected_contract or key in actual_contract:
                if expected_contract.get(key, [] if key == "required_services" else {}) != actual_contract.get(key, [] if key == "required_services" else {}):
                    errors.append({
                        "type": f"{key}_mismatch",
                        "plugin": name,
                        "expected": expected_contract.get(key),
                        "actual": actual_contract.get(key),
                    })
    return errors


def plugin_contract(definition):
    return {
        "config": definition.runtime_schema,
        "required_services": sorted(service.code for service in definition.required_services.all()),
        "actions": definition.actions_schema or {},
    }


@api_view(["POST"])
def validate_runner_contracts(request):
    actual = request.data.get("plugins")
    actual_services = request.data.get("services")
    if not isinstance(actual, dict) or not isinstance(actual_services, dict):
        return Response({"error": "plugins and services must be objects"}, status=400)

    expected = {
        definition.code: plugin_contract(definition)
        for definition in PluginDefinition.objects.filter(is_active=True).prefetch_related("required_services")
    }
    errors = compare_plugin_contracts(expected, actual)
    expected_services = {
        definition.code: definition.runtime_schema
        for definition in ServiceDefinition.objects.filter(is_active=True)
    }
    service_errors = compare_plugin_contracts(expected_services, actual_services)
    for error in service_errors:
        error["service"] = error.pop("plugin")
        error["type"] = error["type"].replace("plugin", "service")
    errors.extend(service_errors)
    return Response({
        "status": "compatible" if not errors else "incompatible",
        "errors": errors,
    })


@api_view(["POST"])
def get_context(request):
    user_data = request.data.get("user")
    chat_data = request.data.get("chat")

    bot : Bot | None = getattr(request, "bot", None)
    log.info("Context request for bot %s", bot.name)

    if not user_data or not chat_data:
        return Response({"error": "user and chat required"}, status=400)

    with transaction.atomic():

        user, _ = upsert_user(user_data)

        chat, _ = upsert_chat(chat_data)
        admin_level = user.admin_level


        ChatMembership.objects.update_or_create(
            user=user,
            chat=chat,
            defaults={
                "joined_at": timezone.now()
            }
        )

        




    

    return Response({
        "user": {
            "id": user.id,
            "telegram_id": user.telegram_id,
            "username": user.username,
            "admin" : admin_level

        },
        "chat": {
            "id": chat.id,
            "telegram_id": chat.chat_id,
            "type": chat.type,
            "title": chat.title,
        },
    })


@api_view(["POST"])
def save_plugin_state(request):
    plugin_name = request.data.get("plugin")
    state = request.data.get("state")
    bot : Bot | None = getattr(request, "bot", None)

    if not plugin_name:
        return Response({"error": "plugin required"}, status=400)

    if state is None:
        return Response({"error": "state required"}, status=400)

    if not isinstance(state, dict):
        return Response({"error": "state must be an object"}, status=400)

    if not isinstance(plugin_name, str) or len(plugin_name) > 100:
        return Response({"error": "invalid plugin"}, status=400)

    if any(not isinstance(key, str) or not key or len(key) > 255 for key in state):
        return Response({"error": "invalid state key"}, status=400)

    with transaction.atomic():
        for key, value in state.items():
            PluginState.objects.update_or_create(
                bot=bot,
                plugin_code=plugin_name,
                key=key,
                defaults={"value": value},
            )

    states = PluginState.objects.filter(bot=bot, plugin_code=plugin_name)
    state_dict = {state.key: state.value for state in states}
    log.info("Saved state for bot %s, plugin %s", bot.name, plugin_name)
    return Response({"status": "success", "state": state_dict})

@api_view(["GET"])
def load_plugin_state(request):
    plugin_name = request.query_params.get("plugin")
    bot : Bot | None = getattr(request, "bot", None)

    if not plugin_name:
        return Response({"error": "plugin required"}, status=400)

    states = PluginState.objects.filter(bot=bot, plugin_code=plugin_name)
    state_dict = {state.key: state.value for state in states}
    log.info("Loaded state for bot %s, plugin %s", bot.name, plugin_name)
    return Response({"status": "success", "state": state_dict})

def upsert_user(user_data):
    telegram_id = user_data["id"]
    username = user_data.get("username")

    user = TelegramUser.objects.filter(
        telegram_id=telegram_id
    ).first()

    if user:
        changed_fields = []

        if user.username != username:
            user.username = username
            changed_fields.append("username")

       

        if changed_fields:
            user.save(update_fields=changed_fields)

        return user, False

    user = None
    if username:
        user = TelegramUser.objects.filter(
            username=username,
            is_placeholder=True
        ).first()

    if user:
        user.telegram_id = telegram_id
        user.is_placeholder = False

        
        user.save(update_fields=[
            "telegram_id",
            "is_placeholder",
        ])

        return user, False

    return TelegramUser.objects.create(
        telegram_id=telegram_id,
        username=username,
    ), True


def upsert_chat(chat_data):
    telegram_id = chat_data["id"]
    chat_type = chat_data.get("type")
    title = chat_data.get("title")

    chat = Chat.objects.filter(
        chat_id=telegram_id
    ).first()

    if chat:
        changed_fields = []

        if chat.type != chat_type:
            chat.type = chat_type
            changed_fields.append("type")

        if chat.title != title:
            chat.title = title
            changed_fields.append("title")

        if changed_fields:
            chat.save(update_fields=changed_fields)

        return chat, False
    
    return Chat.objects.create(
        chat_id=telegram_id,
        type=chat_type,
        title=title,
    ), True


def incompatible_components(expected, actual):
    relevant_actual = {name: actual[name] for name in expected.keys() & actual.keys()}
    return {error["plugin"] for error in compare_plugin_contracts(expected, relevant_actual)}


@api_view(["GET", "POST"])
@transaction.atomic
def get_active_bots(request):
    bot_runner = request.bot_runner
    contracts = None
    if request.method == "POST":
        contracts = request.data
        if not isinstance(contracts, dict) or any(
            not isinstance(contracts.get(kind), dict) for kind in ("plugins", "services")
        ):
            return Response({"error": "plugins and services must be objects"}, status=400)

    # Config writes commit together with a version bump. Hold the bot rows
    # while reading the related settings so each version matches its payload.
    active_bots = Bot.objects.select_for_update(no_key=True).filter(
        is_active=True, runner=bot_runner,
    ).order_by("pk")

    bot_list = []
    for bot in active_bots:
        plugins = bot.plugins.select_related("plugin").filter(is_enabled=True)
        if contracts is not None:
            plugins = plugins.prefetch_related("plugin__required_services")
        services = bot.services.select_related("service").filter(is_enabled=True)
        payload = {
            "id": bot.pk,
            "name": bot.name,
            "platform": bot.platform,
            "plugins": [
                {"name": item.plugin.code, **item.config}
                for item in plugins
            ],
            "services": [
                {"name": item.service.code, **item.config}
                for item in services
            ],
            "actions": [
                {
                    "name": item.name,
                    "plugin": item.plugin.plugin.code,
                    "func_name": item.handler,
                    "type": item.type,
                    "scope": item.scope,
                }
                for item in bot.actions.select_related("plugin__plugin").filter(
                    is_enabled=True, plugin__is_enabled=True
                )
            ],
            "token": bot.token,
            "api_key": bot.api_key,
            "version": bot.version,

        }
        if contracts is not None:
            expected_plugins = {item.plugin.code: plugin_contract(item.plugin) for item in plugins}
            expected_services = {item.service.code: item.service.runtime_schema for item in services}
            incompatible_plugins = incompatible_components(expected_plugins, contracts["plugins"])
            incompatible_services = incompatible_components(expected_services, contracts["services"])
            required_services = {
                code for contract in expected_plugins.values() for code in contract["required_services"]
            }
            incompatible_services.update(required_services - expected_services.keys())
            payload["contract_errors"] = [
                *(f"plugin: {code}" for code in sorted(incompatible_plugins)),
                *(f"service: {code}" for code in sorted(incompatible_services)),
            ]
        bot_list.append(payload)

    return Response({"active_bots": bot_list})


class BotRuntimeReportSerializer(serializers.Serializer):
    bot_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    applied_version = serializers.IntegerField(min_value=1, max_value=2**63 - 1, allow_null=True)
    failed_version = serializers.IntegerField(min_value=1, max_value=2**63 - 1, allow_null=True)
    failure = serializers.ChoiceField(choices=BotRuntimeStatus.Failure.choices, allow_blank=True)
    contract_errors = serializers.ListField(child=serializers.CharField(max_length=109), default=list)


@api_view(["POST"])
def report_bot_runtime(request):
    serializer = BotRuntimeReportSerializer(data=request.data, many=True)
    serializer.is_valid(raise_exception=True)
    reports = {report["bot_id"]: report for report in serializer.validated_data}
    with transaction.atomic():
        assigned_bots = Bot.objects.select_for_update().filter(
            pk__in=reports, runner=request.bot_runner, is_active=True,
        ).order_by("pk")
        reported_at = timezone.now()
        statuses = [
            BotRuntimeStatus(runner=request.bot_runner, reported_at=reported_at, **reports[bot.pk])
            for bot in assigned_bots
        ]
        BotRuntimeStatus.objects.bulk_create(
            statuses, update_conflicts=True, unique_fields=["bot"],
            update_fields=["runner", "applied_version", "failed_version", "failure", "contract_errors", "reported_at"],
        )
    return Response({"status": "ok"})


@api_view(["GET"])
def get_template_pack(request):
    plugin = request.query_params.get("plugin")
    template = request.query_params.get("template")
    bot : Bot | None = getattr(request, "bot", None)

    if (plugin == None or template == None):
        return Response({"error" : "plugin name and template name are required"},status=400)
    
    template_pack = TemplatePack.objects.filter(plugin_name = plugin,code = template,bot = bot).first()

    if (template_pack):
        


        return Response({
            "template_pack": {
                "plugin_name": template_pack.plugin_name,
                "key": template_pack.code,
                "data": template_pack.data,
                "variables_schema": template_pack.variables_schema,
                "version": template_pack.version,
                "type": template_pack.data_type,
                }
            }
        )
    else:
        return Response({"error" : "template_pack_not_found"} , status=404)
