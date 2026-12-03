# core/bot_instance.py
import aiogram
from aiogram import Dispatcher, F as TelegramF
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType as TelegramChatType, ParseMode

import aiohttp
import asyncio
import logging

from core.services.container import ServiceContainer
from core.services import Services
from core.api import Api

from core.adapters.max import MaxAdapter
from core.adapters.telegram import TelegramAdapter
from core.base_plugin import BasePlugin

from aiogram.types import Message as TelegramMessage
from aiogram.filters import Command as TelegramCommand

from maxapi.types import Command as MaxCommand,Message as MaxMessage,MessageCreated as MaxMessageCreated
from maxapi import F as MaxF
from maxapi.enums.chat_type import ChatType as MaxChatType


from core.action import Action, ActionScope, ActionType



import maxapi
log = logging.getLogger("bot.instance")

TELEGRAM_SCOPE_FILTERS = {
    ActionScope.ANY: (),
    ActionScope.PRIVATE: (TelegramF.chat.type == TelegramChatType.PRIVATE,),
    ActionScope.GROUP: (TelegramF.chat.type.in_({TelegramChatType.GROUP, TelegramChatType.SUPERGROUP}),),
}
MAX_MESSAGE_SCOPE_FILTERS = {
    ActionScope.ANY: (),
    ActionScope.PRIVATE: (MaxF.message.recipient.chat_type == MaxChatType.DIALOG,),
    ActionScope.GROUP: (MaxF.message.recipient.chat_type == MaxChatType.CHAT,),
}


class BotInstance:
    def __init__(self, api_key: str, name: str, plugins: list, services: list, actions: list[Action] = None,version: int = 1):
        self.name = name
        self.actions = actions or []

        self.version = version

        self.http_session = aiohttp.ClientSession()
        self.api = Api(self.http_session, api_key)

        self.plugins : list[BasePlugin] = plugins


            

        container = ServiceContainer()

        for service in services:
            container.register(service.name, service)

        self.services = Services(container)

    

    async def _initialize_plugin(self, plugin : BasePlugin):
        if hasattr(plugin, "required_services"):
            self.services.ensure(plugin.required_services)

        plugin.adapter = self.adapter
        plugin.bot_name = self.name
        plugin.bot = self.bot
        plugin.services = self.services
        plugin.api = self.api

    async def shutdown_plugins(self):
        results = await asyncio.gather(
            *(plugin.shutdown() for plugin in self.plugins), return_exceptions=True
        )
        for plugin, result in zip(self.plugins, results):
            if isinstance(result, BaseException):
                log.error("Failed to stop plugin %s for bot %s: %r", plugin.name, self.name, result)

        


    

class TelegramBotInstance(BotInstance):
    def __init__(self, token: str,api_key:str, name: str, plugins: list, services: list, actions: list[Action] = None,version: int = 1):
        self.bot = aiogram.Bot(
            token=token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        super().__init__(api_key, name, plugins, services, actions,version)
        self.dp = Dispatcher()
        self.adapter = TelegramAdapter(self.bot)



            



    async def init_plugins(self):
        for plugin in self.plugins:
            await super()._initialize_plugin(plugin)

            

            await plugin.setup()

            self.dp.include_router(plugin.router)
        self._register_actions()


    def _register_actions(self):


        for action in self.actions:
            self._register_telegram_action(action)

    def _register_telegram_action(self, action: Action):
        scope_filters = TELEGRAM_SCOPE_FILTERS[action.scope]
        for plugin in self.plugins:
            if plugin.name != action.plugin_name:
                continue
            plugin_action = plugin.get_action(action.func_name)
            if plugin_action:
                if action.type == ActionType.COMMAND:
                    async def wrapper(message: TelegramMessage):
                        universal_msg = self.adapter.convert_message(message)
                        return await plugin_action(universal_msg)
                    
                    self.dp.message.register(wrapper, *scope_filters, TelegramCommand(action.name))
                    return
                if action.type == ActionType.CHAT_MEMBER_JOIN:
                    self.dp.chat_member.register(plugin_action, *scope_filters, lambda e: e.new_chat_member.status == "member")
                    return
                if action.type == ActionType.CHAT_MEMBER_LEAVE:
                    self.dp.chat_member.register(plugin_action, *scope_filters, lambda e: e.left_chat_member is not None)
                    return

        print(f"Warning: Command '{action.name}' with function '{action.func_name}' not found in any plugin.")
            
        

            

    async def run(self):
        await self.dp.start_polling(self.bot)

    async def stop_polling(self, polling_task: asyncio.Task) -> None:
        stop_request = asyncio.create_task(self.dp.stop_polling())
        try:
            done, _ = await asyncio.wait(
                (polling_task, stop_request), return_when=asyncio.FIRST_COMPLETED,
            )
            if stop_request in done:
                try:
                    stop_request.result()
                except RuntimeError as error:
                    if str(error) != "Polling is not started":
                        raise
                    polling_task.cancel()
        finally:
            stop_request.cancel()
            await asyncio.gather(stop_request, return_exceptions=True)

    async def shutdown(self):
        try:
            await self.shutdown_plugins()
        finally:
            try:
                await self.bot.session.close()
            finally:
                await self.http_session.close()


class MaxBotInstance(BotInstance):
    def __init__(self, token: str, api_key: str, name: str, plugins: list, services: list, actions: list[Action] = None, version: int = 1):
        self.bot = maxapi.Bot(token)
        super().__init__(api_key, name, plugins, services, actions, version)
        self.dp = maxapi.Dispatcher()
        self.adapter = MaxAdapter(self.bot)
        

        

    async def init_plugins(self):
        
        for plugin in self.plugins:

            await super()._initialize_plugin(plugin)

           
            plugin.dp = self.dp
        
            await plugin.setup()

        self._register_actions()

    def _register_actions(self):
        for action in self.actions:
            self._register_max_action(action)

    def _register_max_action(self, action: Action):
        for plugin in self.plugins:
            if plugin.name != action.plugin_name:
                continue
            plugin_action = plugin.get_action(action.func_name)

            if not plugin_action:
                continue

            if action.type == ActionType.COMMAND:
                async def wrapper(event: MaxMessageCreated):
                    universal_msg = self.adapter.convert_message(event)
                    return await plugin_action(universal_msg)
                
                self.dp.message_created.register(
                    wrapper, *MAX_MESSAGE_SCOPE_FILTERS[action.scope], MaxCommand(action.name),
                )
                return

            if action.type in (ActionType.CHAT_MEMBER_JOIN, ActionType.CHAT_MEMBER_LEAVE):
                if action.scope == ActionScope.PRIVATE:
                    return
                scope_filters = (~MaxF.is_channel,) if action.scope == ActionScope.GROUP else ()
                observer = self.dp.user_added if action.type == ActionType.CHAT_MEMBER_JOIN else self.dp.user_removed
                observer.register(plugin_action, *scope_filters)
                return

        print(f"Warning: Action '{action.name}' not found")

    async def run(self):
        await self.dp.start_polling(self.bot)

    async def shutdown(self):
        try:
            await self.dp.stop_polling()
        finally:
            try:
                await self.shutdown_plugins()
            finally:
                try:
                    await self.bot.close_session()
                finally:
                    await self.http_session.close()
