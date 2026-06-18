import asyncio
import logging
import sys
import os
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram import Router


from core.bot_instance import TelegramBotInstance
from core.bot_instance import MaxBotInstance

from telegram_plugins.compliment.plugin import ComplimentPlugin
from telegram_plugins.birthday.plugin import BirthdayPlugin
from telegram_plugins.work_experience.plugin import WorkExperiencePlugin
from telegram_plugins.welcome.plugin import WelcomePlugin
from telegram_plugins.start.plugin import StartPlugin
from telegram_plugins.memes.plugin import MemePlugin
from telegram_plugins.march8.plugin import March8Plugin
from telegram_plugins.employee_info.plugin import EmployeeInfoPlugin
from telegram_plugins.clever_shma.plugin import CleverShmaPlugin


from core.templates import BOT_2_BIRTHDAY_TEMPLATES, BOT_1_BIRTHDAY_TEMPLATES
from core.templates import BOT_2_WORK_TEMPLATES, BOT_1_WORK_TEMPLATES
from core.templates import BOT_1_WELCOME_TEMPLATE, BOT_1_WELCOME_QUESTIONS
from core.templates import BOT_2_WELCOME_TEMPLATE, BOT_2_WELCOME_QUESTIONS
from core.templates import BOT_3_WELCOME_TEMPLATE,BOT_3_WELCOME_QUESTIONS,BOT_3_WORK_TEMPLATES,BOT_3_BIRTHDAY_TEMPLATES
from core.templates import BOT_2_START_TEMPLATES, BOT_1_START_TEMPLATES,BOT_3_START_TEMPLATES
from core.templates import BOT_2_MARCH8_TEMPLATE, BOT_1_MARCH8_TEMPLATE

from core.templates import BOT_4_BIRTHDAY_TEMPLATES,BOT_4_WORK_TEMPLATES,BOT_4_WELCOME_TEMPLATE,BOT_4_WELCOME_QUESTIONS


from services.people_directory import PeopleDirectoryService

from core.action import Action, ActionType

from core.bot_runner import BotRunner


load_dotenv()

is_testing = os.getenv("TESTING", "false").lower() == "true"


async def main() -> None:
    if not is_testing:

        not_shma_bot_instance = TelegramBotInstance(
            token=os.getenv("NOT_SHMA_BOT_TOKEN", ""),
            api_key=os.getenv("NOT_SHMA_API_KEY",""),
            name="NotShmaBot",
            plugins=[
                CleverShmaPlugin(),
            ],
            services=[]
        )

        bot_2_bot_instance = TelegramBotInstance(
            token=os.getenv("BOT_2_BOT_TOKEN", ""),
            api_key=os.getenv("BOT_2_API_KEY",""),
            name="Bot_2Bot",
            plugins=[
                ComplimentPlugin(),
                BirthdayPlugin(
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_2/birthday",
                    people_source="bot_2_people_birthdays",
                    hour=6,
                    minute=0,
                    chat_id="-1"
                ),
                WorkExperiencePlugin(
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/bot_2/work",
                    people_source="bot_2_people_work",
                    hour=6,
                    minute=0,
                    chat_id="-1"
                ),

                WelcomePlugin(
                    base_template=BOT_2_WELCOME_TEMPLATE,
                    questions=BOT_2_WELCOME_QUESTIONS,
                    n_questions=3,
                    ),

                StartPlugin(
                    messages=BOT_2_START_TEMPLATES
                ),
                # MemePlugin(),
                March8Plugin(
                    template=BOT_2_MARCH8_TEMPLATE,
                    storage_dir="data/bot_2/march8",
                    hour=6,
                    minute=0,
                    photo = "data/bot_2/march8/image.jpg",
                    chat_id="-1"

                ),

                EmployeeInfoPlugin(
                    sources=["bot_2_people"],
                    available_nicknames=['example_user_08', 'example_user_06', 'example_user_07', 'example_user_09', 'example_user_04', 'example_user_05', 'example_user_02', 'example_user_03'],
                    available_chats=["Забота bot_2 2025","test"],
                    scope_chats = [-1003575870359]
                
                ),

            ],
            services=[
                PeopleDirectoryService(
                    sources={
                         "bot_2_people_birthdays": {
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio",),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "birthday": 2,
                                "photo_url": 3
                        }
                        },
                        "bot_2_people_work": {
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio",),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "start_date": 2,
                                "photo_url": 3
                        }
                        },
                        "bot_2_people": {
                            "url": "https://example.invalid/document",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                # база
                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",

                                # занятость / hr
                                "employment_type": "формат трудоустройства",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                # даты
                                "start_date": "дата выхода",
                                "birthday": "день рождения",
                                "probation_end": "окончание ИС",

                                # тепловые / встречи (исправлены названия)
                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                # hr данные
                                "employee_card": "Карточка сотрдуника",

                                # человек
                                "gender": "пол",
                                "stack": "Специализация",

                                # орг структура
                                "manager": "Руководитель",
                                "project": "Точка",  # тут спорно, но лучше чем терять поле

                                # контакты
                                "phone": "Телефон",
                                "telegram_contact": "Телеграм",

                                # доп
                                "children": "дети",
                                "address": "адрес проживания",

                                # медиа
                                "photo_url": "фото для поздравления",
                            }
                        },
                    },
                    cache_ttl=300,
                )
            ],
            actions=[
                Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
                Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
                Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
                Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
                Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
            ],
        )

        

        botmesh_bot_instance = TelegramBotInstance(
            token=os.getenv("BOTMESH_BOT_TOKEN", ""),
            api_key=os.getenv("BOTMESH_API_KEY",""),
            name="BotmeshBot",
            plugins=[
                StartPlugin(
                    messages=BOT_2_START_TEMPLATES
                ),
            ],
            services=[
                PeopleDirectoryService(
                    sources={},
                        
                    cache_ttl=300,
                        

                )]
        )
        bot_3_bot_instance = TelegramBotInstance(
            token=os.getenv("BOT_3_BOT_TOKEN", ""),
            api_key=os.getenv("BOT_3_API_KEY",""),

            name="Bot_3Bot",
            plugins=[
                WelcomePlugin(BOT_3_WELCOME_TEMPLATE,
                              BOT_3_WELCOME_QUESTIONS,
                              ),
                StartPlugin(BOT_3_START_TEMPLATES),
                BirthdayPlugin(
                    templates=BOT_3_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_3/birthday",
                    people_source="bot_3_people",
                    hour=7,
                    minute=0,
                    chat_id="-2",
                ),
                WorkExperiencePlugin(
                    templates_by_years=BOT_3_WORK_TEMPLATES,
                    storage_dir="data/bot_3/work",
                    people_source="bot_3_people",
                    hour=7,
                    minute=0,
                    chat_id="-2",
                )

            ],
            services=[
                PeopleDirectoryService(
                    sources={
                       
                        "bot_3_people": {
                            "url": "https://example.invalid/document",
                            "service_account_b64": os.getenv("BOTMESH_GOOGLE_CREDENTIALS_BASE64", ""),
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                # база
                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",

                                # занятость / hr
                                "employment_type": "формат трудоустройства",
                                "zone": "Зона",
                                # "risk": "Риск ухода",
                                "comments": "комментарии",

                                # даты
                                "start_date": "дата выхода",
                                "birthday": "день рождения",
                                "probation_end": "окончание ИС",

                                # тепловые / встречи (исправлены названия)
                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                # hr данные
                                "employee_card": "Карточка сотрдуника",

                                # человек
                                "gender": "пол",
                                "stack": "Специализация",

                                # орг структура
                                "manager": "Руководитель",
                                "project": "Точка",  # тут спорно, но лучше чем терять поле

                                # контакты
                                "phone": "Телефон",
                                "username": "контакт ТГ",

                                # доп
                                "children": "дети",
                                "address": "адрес проживания",

                                # медиа
                                "photo_url": "фото для поздравления",
                            }
                        },
                        
                        
                    },
                    cache_ttl=300,
                )
                ],
            actions=[
                Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
                Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
                Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
                Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
                Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
            ],
        )

        bot_2_max_bot_instance = MaxBotInstance(
            token=os.getenv("BOT_2_MAX_BOT_TOKEN", ""),
            api_key=os.getenv("BOT_2_MAX_API_KEY",""),
            name="Bot_2MaxBot",
            plugins=[
                BirthdayPlugin(
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_2/max/birthday",
                    people_source="bot_2_people_birthdays",
                    hour=6,
                    minute=0,
                    chat_id="-4",
                ),
                WorkExperiencePlugin(
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/bot_2/max/work",
                    people_source="bot_2_people_work",
                    hour=6,
                    minute=0,
                    chat_id="-4"
                
                ),
                EmployeeInfoPlugin(
                    sources=["bot_2_people"],
                    available_nicknames=['example_user_01', 'example_user_16', 'example_user_11', 'example_user_13', 'example_user_14', 'example_user_15', 'example_user_12'],
                    available_chats=["Забота bot_2🧡","Ы"],
                
                ),
                WelcomePlugin(
                    base_template=BOT_2_WELCOME_TEMPLATE,
                    questions=BOT_2_WELCOME_QUESTIONS,
                    n_questions=3,
                ),

                
            ],
            services=[
                PeopleDirectoryService(
                    sources={
                        "bot_2_people_birthdays": {
                            "name": "bot_2_people_birthdays",
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio",),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "birthday": 2,
                                "photo_url": 3
                        }
                        },
                        "bot_2_people_work": {
                            "name": "bot_2_people_work",
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio",),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "start_date": 2,
                                "photo_url": 3
                        }
                        },
                        "bot_2_people": {
                            "url": "https://example.invalid/document",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                # база
                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",

                                # занятость / hr
                                "employment_type": "формат трудоустройства",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                # даты
                                "start_date": "дата выхода",
                                "birthday": "день рождения",
                                "probation_end": "окончание ИС",

                                # тепловые / встречи (исправлены названия)
                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                # hr данные
                                "employee_card": "Карточка сотрдуника",

                                # человек
                                "gender": "пол",
                                "stack": "Специализация",

                                # орг структура
                                "manager": "Руководитель",
                                "project": "Точка",  # тут спорно, но лучше чем терять поле

                                # контакты
                                "phone": "Телефон",
                                "telegram_contact": "Телеграм",

                                # доп
                                "children": "дети",
                                "address": "адрес проживания",

                                # медиа
                                "photo_url": "фото для поздравления",
                            }
                        },
                        
                    },
                    cache_ttl=300,
                )
            ],
            actions=[
                Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
                Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
                Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
                Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
                Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
            ],
        )

        bot_4_max_bot_instance = MaxBotInstance(
            token=os.getenv("BOT_4_MAX_BOT_TOKEN", ""),
            api_key=os.getenv("BOT_4_MAX_API_KEY",""),
            name="Bot_4MaxBot",
            plugins=[
                BirthdayPlugin(
                    templates=BOT_4_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_4/max/birthday",
                    people_source="bot_4_people",
                    hour=7,
                    minute=0,
                ),
                WorkExperiencePlugin(
                    templates_by_years=BOT_4_WORK_TEMPLATES,
                    storage_dir="data/bot_4/max/work",
                    people_source="bot_4_people",
                    hour=7,
                    minute=0,
                ),
                
                WelcomePlugin(
                    base_template=BOT_4_WELCOME_TEMPLATE,
                    questions=BOT_4_WELCOME_QUESTIONS,
                    
                ),
            ],
            services=[
                PeopleDirectoryService(
                    sources={
                        "bot_4_people": {
                            "url": "https://example.invalid/document",
                            "service_account_b64": os.getenv("BOTMESH_GOOGLE_CREDENTIALS_BASE64", ""),
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                "fio": "Сотрудник",
                                "start_date": "Дата приема",
                                "birthday": "День рождения",

                            }
                        },
                        
                        
                    },
                    cache_ttl=300,
                )
            ],
            actions=[
                Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
                Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
                Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
                Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
                Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
                Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
            ],
        )

        await bot_2_bot_instance.init_plugins()
        await bot_2_max_bot_instance.init_plugins()
        # await bot_1_bot_instance.init_plugins()
        #
        await botmesh_bot_instance.init_plugins()
        await bot_3_bot_instance.init_plugins()
        await not_shma_bot_instance.init_plugins()
        await bot_4_max_bot_instance.init_plugins()


        tasks = [
            asyncio.create_task(bot_2_bot_instance.run()),
            # asyncio.create_task(bot_1_bot_instance.run()),
            asyncio.create_task(botmesh_bot_instance.run()),
            asyncio.create_task(bot_3_bot_instance.run()),
            asyncio.create_task(not_shma_bot_instance.run()),
            asyncio.create_task(bot_2_max_bot_instance.run()),
            asyncio.create_task(bot_4_max_bot_instance.run()),
            
        ]

        try:
            await asyncio.gather(*tasks)
        except (asyncio.CancelledError, KeyboardInterrupt):
            logging.info("Shutting down gracefully...")

            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

            await bot_2_bot_instance.shutdown()
            # await bot_1_bot_instance.shutdown()
            await botmesh_bot_instance.shutdown()
            await bot_3_bot_instance.shutdown()
            await not_shma_bot_instance.shutdown()
            await bot_2_max_bot_instance.shutdown()
            await bot_4_max_bot_instance.shutdown()

    else:
        logging.info("Running in testing mode.")

        # max_test_bot_instance = MaxBotInstance(
        #     token=os.getenv("MAX_TEST_BOT_TOKEN", ""),
        #     api_key=os.getenv("MAX_TEST_API_KEY",""),
        #     name="MaxTestBot",
        #     plugins=[
        #         BirthdayPlugin(
        #             templates=BOT_4_BIRTHDAY_TEMPLATES,
        #             storage_dir="data/testing/birthdayMax",
        #             people_source="bot_4_people",
        #             hour=7,
        #             minute=0,
        #             chat_id="-5",
        #         ),
        #         WorkExperiencePlugin(
        #             templates_by_years=BOT_4_WORK_TEMPLATES,
        #             storage_dir="data/testing/workMax",
        #             people_source="bot_4_people",
        #             hour=7,
        #             minute=0,
        #             chat_id="-5",
        #         ),
        #         EmployeeInfoPlugin(
        #             sources=["bot_4_people"],
        #             available_nicknames=['example_user_10', 'example_user_06', 'example_user_17'],
        #             available_chats=[""],
        #         ),
        #         WelcomePlugin(
        #             base_template=BOT_4_WELCOME_TEMPLATE,
        #             questions=BOT_4_WELCOME_QUESTIONS,
                    
        #         ),
        #     ],
        #     services=[
        #         PeopleDirectoryService(
        #             sources={
        #                 "bot_3_people": {
        #                     "url": "https://example.invalid/document",
        #                     "service_account_b64": os.getenv("BOTMESH_GOOGLE_CREDENTIALS_BASE64", ""),
        #                     "mode": "named",
        #                     "required_fields": ("fio",),
        #                     "fields_mapping": {

        #                         # база
        #                         "fio": "ФИО",
        #                         "status": "Статус",
        #                         "position": "Должность",

        #                         # занятость / hr
        #                         "employment_type": "формат трудоустройства",
        #                         "zone": "Зона",
        #                         # "risk": "Риск ухода",
        #                         "comments": "комментарии",

        #                         # даты
        #                         "start_date": "дата выхода",
        #                         "birthday": "день рождения",
        #                         "probation_end": "окончание ИС",

        #                         # тепловые / встречи (исправлены названия)
        #                         "last_heat": "Дата посл  тепловой с Заботой",
        #                         "next_heat": "Дата след тепловой",

        #                         "last_1to1": "Дата посл 1 to 1 с рук",
        #                         "next_1to1": "Дата след 1 to 1 с рук",

        #                         # hr данные
        #                         "employee_card": "Карточка сотрдуника",

        #                         # человек
        #                         "gender": "пол",
        #                         "stack": "Специализация",

        #                         # орг структура
        #                         "manager": "Руководитель",
        #                         "project": "Точка",  # тут спорно, но лучше чем терять поле

        #                         # контакты
        #                         "phone": "Телефон",
        #                         "username": "контакт ТГ",

        #                         # доп
        #                         "children": "дети",
        #                         "address": "адрес проживания",

        #                         # медиа
        #                         "photo_url": "фото для поздравления",
        #                     }
        #                 },
        #                 "bot_4_people": {
        #                     "url": "https://example.invalid/document",
        #                     "service_account_b64": os.getenv("BOTMESH_GOOGLE_CREDENTIALS_BASE64", ""),
        #                     "mode": "named",
        #                     "required_fields": ("fio",),
        #                     "fields_mapping": {

        #                         "fio": "Сотрудник",
        #                         "start_date": "Дата приема",
        #                         "birthday": "День рождения",

        #                     }
        #                 },
                        
                        
        #             },
        #             cache_ttl=300,
        #         )
        #     ],
        #     actions=[
        #         Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
        #         Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
        #         Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
        #         Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
        #         Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
        #         Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
        #         Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
        #     ],

        # )

        bot_runner = BotRunner(api_key=os.getenv("BOT_RUNNER_API_KEY", ""))



        # test_bot_instance = TelegramBotInstance(
        #     token=os.getenv("TEST_BOT_TOKEN", ""),
        #     api_key=os.getenv("TEST_API_KEY",""),
        #     name="TestBot",
        #     plugins=[
        #         # CleverShmaPlugin(),
        #         ComplimentPlugin(),
        #         BirthdayPlugin(
        #             templates=BOT_3_BIRTHDAY_TEMPLATES,
        #             storage_dir="data/testing/birthday",
        #             people_source="bot_3_people",
        #             hour=7,
        #             minute=0,
        #             chat_id="-3",
                    
        #         ),
        #         WorkExperiencePlugin(
        #             templates_by_years=BOT_3_WORK_TEMPLATES,
        #             storage_dir="data/testing/work",
        #             people_source="bot_3_people",
        #             hour=7,
        #             minute=0,
        #             chat_id="-3",

                
        #         ),

        #         WelcomePlugin(
        #             base_template=BOT_3_WELCOME_TEMPLATE,
        #             questions=BOT_3_WELCOME_QUESTIONS,
        #             n_questions=3,
        #             ),

        #         StartPlugin(
        #             messages=BOT_3_START_TEMPLATES
        #         ),
        #         MemePlugin(),
        #         March8Plugin(
        #             template=BOT_1_MARCH8_TEMPLATE,
        #             storage_dir="data/testing/march8",
        #             hour=0,
        #             minute=0,
        #             photo = "data/testing/march8/image.png"
        #         ),
        #         EmployeeInfoPlugin(
        #             sources=["bot_3_people"],
        #             available_nicknames=['example_user_10', 'example_user_06'],
        #             available_chats=["test"],
        #             scope_chats=[-3]
                    
                
        #         ),
        #         ],
        #     services=[
        #         PeopleDirectoryService(
        #             sources={
        #                 "bot_3_people": {
        #                     "name": "bot_3_people",
        #                     "url": "https://example.invalid/document",
        #                     "service_account_b64": os.getenv("BOTMESH_GOOGLE_CREDENTIALS_BASE64", ""),
        #                     "mode": "named",
        #                     "required_fields": ("fio",),
        #                     "fields_mapping": {

        #                         # база
        #                         "fio": "ФИО",
        #                         "status": "Статус",
        #                         "position": "Должность",

        #                         # занятость / hr
        #                         "employment_type": "формат трудоустройства",
        #                         "zone": "Зона",
        #                         # "risk": "Риск ухода",
        #                         "comments": "комментарии",

        #                         # даты
        #                         "start_date": "дата выхода",
        #                         "birthday": "день рождения",
        #                         "probation_end": "окончание ИС",

        #                         # тепловые / встречи (исправлены названия)
        #                         "last_heat": "Дата посл  тепловой с Заботой",
        #                         "next_heat": "Дата след тепловой",

        #                         "last_1to1": "Дата посл 1 to 1 с рук",
        #                         "next_1to1": "Дата след 1 to 1 с рук",

        #                         # hr данные
        #                         "employee_card": "Карточка сотрдуника",

        #                         # человек
        #                         "gender": "пол",
        #                         "stack": "Специализация",

        #                         # орг структура
        #                         "manager": "Руководитель",
        #                         "project": "Точка",  # тут спорно, но лучше чем терять поле

        #                         # контакты
        #                         "phone": "Телефон",
        #                         "username": "контакт ТГ",

        #                         # доп
        #                         "children": "дети",
        #                         "address": "адрес проживания",

        #                         # медиа
        #                         "photo_url": "фото для поздравления",
        #                     }
        #                 },


        #             },
        #             cache_ttl=300,
        #         )
        #     ],
        #     actions=[
        #         Action(name="birthday_test", func_name="birthday_test", scope="private", type=ActionType.COMMAND),
        #         Action(name="birthday_chat_status", func_name="birthday_chat_status", scope="private", type=ActionType.COMMAND),
        #         Action(name="user_join", func_name="handle_chat_member_join", scope="private", type=ActionType.CHAT_MEMBER_JOIN),
        #         Action(name="register_birthday_chat", func_name="birthday_register_chat", scope="private", type=ActionType.COMMAND),
        #         Action(name="work_test", func_name="work_test", scope="private", type=ActionType.COMMAND),
        #         Action(name="work_chat_status", func_name="work_chat_status", scope="private", type=ActionType.COMMAND),
        #         Action(name="register_work_chat", func_name="work_register_chat", scope="private", type=ActionType.COMMAND),
        #     ],


        # )
        # # await test_bot_instance.init_plugins()
        # await max_test_bot_instance.init_plugins()

        tasks = [
            # asyncio.create_task(test_bot_instance.run()), 
            # asyncio.create_task(max_test_bot_instance.run()),
        ]

        try:
            await asyncio.gather(*tasks)
            await bot_runner.run()

        except (asyncio.CancelledError, KeyboardInterrupt):
            logging.info("Shutting down gracefully...")

            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)


            # await test_bot_instance.shutdown()
            # await max_test_bot_instance.shutdown()

        finally:
            await bot_runner.shutdown()
            

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Stopped by user.")