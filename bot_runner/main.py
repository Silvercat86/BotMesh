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

from max_plugins.birthday_plugin.plugin import MaxBirthdayPlugin

from core.templates import BOT_2_BIRTHDAY_TEMPLATES, BOT_1_BIRTHDAY_TEMPLATES
from core.templates import BOT_2_WORK_TEMPLATES, BOT_1_WORK_TEMPLATES
from core.templates import BOT_1_WELCOME_TEMPLATE, BOT_1_WELCOME_QUESTIONS
from core.templates import BOT_2_WELCOME_TEMPLATE, BOT_2_WELCOME_QUESTIONS
from core.templates import BOT_3_WELCOME_TEMPLATE,BOT_3_WELCOME_QUESTIONS
from core.templates import BOT_2_START_TEMPLATES, BOT_1_START_TEMPLATES,BOT_3_START_TEMPLATES
from core.templates import BOT_2_MARCH8_TEMPLATE, BOT_1_MARCH8_TEMPLATE


from services.people_directory import PeopleDirectoryService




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
                    csv_path="https://example.invalid/document",
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_2/birthday",
                    hour=9,
                    minute=0,
                    dry_run=False,
                    chat_file="data/bot_2/birthday/chats.txt",
                ),
                WorkExperiencePlugin(
                    csv_path="https://example.invalid/document",
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/bot_2/work",
                    hour=9,
                    minute=0,
                    dry_run=False,
                    chat_file="data/bot_2/birthday/chats.txt",
                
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
                    chat_file="data/bot_2/birthday/chats.txt",
                    storage_dir="data/bot_2/march8",
                    hour=9,
                    minute=0,
                    photo = "data/bot_2/march8/image.jpg"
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
                        "birthdays": {
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio", "birthday"),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "birthday": 2,
                                "photo": 3
                            },
                        },
                        "bot_2_people": {
                            "name": "bot_2_people",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode" : "named",
                            "url": "https://example.invalid/document",
                            "fields_mapping": {

                                "fio": "ФИО",
                                "birthday":"день рождения",
                                "status": "Статус",

                                "position": "Должность",
                                "stack": "Специализация",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "probation_end": "окончание ИС",

                                "employee_card": "Карточка сотрдуника",

                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",

                                "manager": "Руководитель",

                                "phone": "Телефон",
                                "telegram_contact": "Телеграм",

                                "employment_type": "формат трудоустройства",

                                "children": "дети",
                                "address": "Точка",

                            },
                        },
                        

                    },
                    cache_ttl=300,
                )
            ]
        )

        # bot_1_bot_instance = BotInstance(
        #     token=os.getenv("BOT_1_BOT_TOKEN", ""),
        #     api_key=os.getenv("BOT_1_API_KEY",""),

        #     name="Bot_1Bot",
        #     plugins=[
        #         ComplimentPlugin(),
        #         BirthdayPlugin(
        #             csv_path="https://example.invalid/document",
        #             templates=BOT_1_BIRTHDAY_TEMPLATES,
        #             storage_dir="data/bot_1/birthday",
        #             hour=9,
        #             minute=0,
        #             dry_run=False,
        #             chat_file="data/bot_1/birthday/chats.txt",
        #         ),
        #         WorkExperiencePlugin(
        #             csv_path="https://example.invalid/document",
        #             templates_by_years=BOT_1_WORK_TEMPLATES,
        #             storage_dir="data/bot_1/work",
        #             hour=9,
        #             minute=0,
        #             dry_run=False,
        #             chat_file="data/bot_1/birthday/chats.txt",
        #             column_map={
        #                 "fio": "фио",
        #                 "username": "контакт тг",
        #                 "start_date": "дата выхода",
        #                 "photo": "Фото"
        #             },
        #         ),
        #         WelcomePlugin(
        #             base_template=BOT_1_WELCOME_TEMPLATE,
        #             questions=BOT_1_WELCOME_QUESTIONS,
        #             n_questions=3,

        #         ),
        #         StartPlugin(
        #             messages=BOT_1_START_TEMPLATES
        #         ),
        #         MemePlugin(),
        #         March8Plugin(
        #             template=BOT_1_MARCH8_TEMPLATE,
        #             chat_file="data/bot_1/birthday/chats.txt",
        #             storage_dir="data/bot_1/march8",
        #             hour=9,
        #             minute=0,
        #             photo = "data/bot_1/march8/image.jpg"
        #         ),
        #     ],
        #     services=[
        #         PeopleDirectoryService(
        #             sources={
        #                 "birthdays": {
        #                     "url": "https://example.invalid/document",
        #                     "mode": "indexed",
        #                     "required_fields": ("fio", "birthday"),
        #                     "fields_mapping": {
        #                         "fio": 0,
        #                         "username": 1,
        #                         "birthday": 2,
        #                         "photo": 3
        #                     },
        #                 },
                        

        #             },
        #             cache_ttl=300,
        #         )
        #     ]
            
        # )

        botmesh_bot_instance = TelegramBotInstance(
            token=os.getenv("BOTMESH_BOT_TOKEN", ""),
            api_key=os.getenv("BOTMESH_API_KEY",""),
            name="BotmeshBot",
            plugins=[
                EmployeeInfoPlugin(),
                StartPlugin(
                    messages=BOT_2_START_TEMPLATES
                ),
            ],
            services=[
                PeopleDirectoryService(
                    sources={
                        "bot_1_people": {
                            "url": "https://example.invalid/document",
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",
                                "workload": "Занятость",
                                "employment_type": "формат трудоустройства",
                                "format": "Форма",
                                "engagement": "Вовлеченность",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "current_date": "текущая дата",
                                "probation_end": "окончание ИС",

                                "resume": "Резюме",
                                "offer": "Оффер",
                                "employee_card": "Карточка сотрудника",

                                "last_heat": "Дата последней  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",
                                "stack": "Стэк",
                                "project": "Проект",
                                "project_description": "Описание проекта",

                                "manager": "Руководитель",

                                "phone": "Телефон",

                                "welcome_training": "Вэлком тренинг",

                                "salary": "Зарплата-ставка",
                                "social_package": "доступный соц пакет",
                                "salary_changes": "изменения по зп",

                                "children": "дети",
                                "address": "адрес проживания",

                                "telegram_contact": "контакт ТГ",
                                "username": "контакт ТГ",

                                "email": "почта",

                                "birthday": "День рождения",

                                "emergency_contact": "контакт эккстреснгой свзяи",
                        },},
                        "bot_2_people_birthdays": {
                            "url": "https://example.invalid/document",
                            "mode": "indexed",
                            "required_fields": ("fio",),
                            "fields_mapping": {
                                "fio": 0,
                                "username": 1,
                                "birthday": 2,
                                "photo": 3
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
                                "photo": 3
                        }
                        },},
                        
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
            ],
            services=[
                ]
        )

        bot_2_max_bot_instance = MaxBotInstance(
            token=os.getenv("BOT_2_MAX_BOT_TOKEN", ""),
            api_key=os.getenv("BOT_2_MAX_API_KEY",""),
            name="Bot_2MaxBot",
            plugins=[
                BirthdayPlugin(
                    csv_path="https://example.invalid/document",
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/bot_2/max/birthday",
                    hour=9,
                    minute=0,
                    dry_run=False,
                    chat_id="-4",
                ),
                WorkExperiencePlugin(
                    csv_path="https://example.invalid/document",
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/bot_2/max/work",
                    hour=9,
                    minute=0,
                    dry_run=False,
                    chat_id="-4"
                
                ),
                
            ],
            services=[
                PeopleDirectoryService(
                    sources={
                        "bot_2_people": {
                            "name": "bot_2_people",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode" : "named",
                            "url": "https://example.invalid/document",
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",

                                "position": "Должность",
                                "stack": "Специализация",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "probation_end": "окончание ИС",

                                "employee_card": "Карточка сотрдуника",

                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",
                            },
                        },
                    },
                    cache_ttl=300,
                )
            ]
        )


        await bot_2_bot_instance.init_plugins()
        await bot_2_max_bot_instance.init_plugins()
        # await bot_1_bot_instance.init_plugins()
        #
        await botmesh_bot_instance.init_plugins()
        await bot_3_bot_instance.init_plugins()
        await not_shma_bot_instance.init_plugins()

        tasks = [
            asyncio.create_task(bot_2_bot_instance.run()),
            # asyncio.create_task(bot_1_bot_instance.run()),
            asyncio.create_task(botmesh_bot_instance.run()),
            asyncio.create_task(bot_3_bot_instance.run()),
            asyncio.create_task(not_shma_bot_instance.run()),
            asyncio.create_task(bot_2_max_bot_instance.run()),
            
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

    else:
        logging.info("Running in testing mode.")

        max_test_bot_instance = MaxBotInstance(
            token=os.getenv("MAX_TEST_BOT_TOKEN", ""),
            api_key=os.getenv("MAX_TEST_API_KEY",""),
            name="MaxTestBot",
            plugins=[
                BirthdayPlugin(
                    csv_path="https://example.invalid/document",
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/testing/birthdayMax",
                    hour=7,
                    minute=0,
                    chat_id="-5",
                ),
                WorkExperiencePlugin(
                    csv_path="https://example.invalid/document",
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/testing/workMax",
                    hour=7,
                    minute=0,
                    chat_id="-5",
                ),
            ],
            services=[
                PeopleDirectoryService(
                    sources={
                       
                        "bot_1_people": {
                            "name": "bot_1_people",
                            "url": "https://example.invalid/document",
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",
                                "workload": "Занятость",
                                "employment_type": "формат трудоустройства",
                                "format": "Форма",
                                "engagement": "Вовлеченность",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "current_date": "текущая дата",
                                "probation_end": "окончание ИС",

                                "resume": "Резюме",
                                "offer": "Оффер",
                                "employee_card": "Карточка сотрудника",

                                "last_heat": "Дата последней  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",
                                "stack": "Стэк",
                                "project": "Проект",
                                "project_description": "Описание проекта",

                                "manager": "Руководитель",

                                "phone": "Телефон",

                                "welcome_training": "Вэлком тренинг",

                                "salary": "Зарплата-ставка",
                                "social_package": "доступный соц пакет",
                                "salary_changes": "изменения по зп",

                                "children": "дети",
                                "address": "адрес проживания",

                                "telegram_contact": "контакт ТГ",
                                "username": "контакт ТГ",

                                "email": "почта",

                                "birthday": "День рождения",

                                "emergency_contact": "контакт эккстреснгой свзяи",
                            },
                        },
                        # "bot_2_people_birthdays": {
                        #     "name": "bot_2_people_birthdays",
                        #     "url": "https://example.invalid/document",
                        #     "mode": "indexed",
                        #     "required_fields": ("fio",),
                        #     "fields_mapping": {
                        #         "fio": 0,
                        #         "username": 1,
                        #         "birthday": 2,
                        #         "photo_url": 3
                        # }
                        # },
                        # "bot_2_people_work": {
                        #     "name": "bot_2_people_work",
                        #     "url": "https://example.invalid/document",
                        #     "mode": "indexed",
                        #     "required_fields": ("fio",),
                        #     "fields_mapping": {
                        #         "fio": 0,
                        #         "username": 1,
                        #         "start_date": 2,
                        #         "photo_url": 3
                        # }
                        # },
                        # "bot_2_people": {
                        #     "name": "bot_2_people",
                        #     "type" : "mixed",
                        #     "sources": ["bot_2_people_birthdays", "bot_2_people_work"],
                        #     "key_field": "username",
                        #     "field_mapping": {
                        #         "fio" : "bot_2_people_birthdays",
                        #         "username" : "bot_2_people_birthdays",
                        #         "birthday" : "bot_2_people_birthdays",
                        #         "photo_url" : "bot_2_people_birthdays",
                        #         "start_date" : "bot_2_people_work",
                        #     }
                        # },
                        "bot_2_people": {
                            "name": "bot_2_people",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode" : "named",
                            "url": "https://example.invalid/document",
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",

                                "position": "Должность",
                                "stack": "Специализация",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "probation_end": "окончание ИС",

                                "employee_card": "Карточка сотрдуника",

                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",

                                "manager": "Руководитель",

                                "phone": "Телефон",

                                "employment_type": "формат трудоустройства",

                                "children": "дети",
                                "address": "Точка",

                            },
                        },

                    },
                    cache_ttl=300,
                )
            ]

        )

        test_bot_instance = TelegramBotInstance(
            token=os.getenv("TEST_BOT_TOKEN", ""),
            api_key=os.getenv("TEST_API_KEY",""),
            name="TestBot",
            plugins=[
                # CleverShmaPlugin(),
                ComplimentPlugin(),
                BirthdayPlugin(
                    csv_path="https://example.invalid/document",
                    templates=BOT_2_BIRTHDAY_TEMPLATES,
                    storage_dir="data/testing/birthday",
                    hour=7,
                    minute=0,
                    dry_run=False,
                    chat_file="data/testing/birthday/chat.txt",
                ),
                WorkExperiencePlugin(
                    csv_path="https://example.invalid/document",
                    templates_by_years=BOT_2_WORK_TEMPLATES,
                    storage_dir="data/testing/work",
                    hour=9,
                    minute=0,
                    dry_run=False,
                    chat_file="data/testing/birthday/chat.txt",
                
                ),

                WelcomePlugin(
                    base_template=BOT_2_WELCOME_TEMPLATE,
                    questions=BOT_2_WELCOME_QUESTIONS,
                    n_questions=3,
                    ),

                StartPlugin(
                    messages=BOT_2_START_TEMPLATES
                ),
                MemePlugin(),
                March8Plugin(
                    template=BOT_1_MARCH8_TEMPLATE,
                    chat_file="data/testing/birthday/chat.txt",
                    storage_dir="data/testing/march8",
                    hour=0,
                    minute=0,
                    photo = "data/testing/march8/image.png"
                ),
                EmployeeInfoPlugin(
                    sources=["bot_1_people","bot_2_people"],
                    available_nicknames=['example_user_10', 'example_user_06'],
                    available_chats=["test"],
                    scope_chats=[-3]
                    
                
                ),
                ],
            services=[
                PeopleDirectoryService(
                    sources={
                       
                        "bot_1_people": {
                            "name": "bot_1_people",
                            "url": "https://example.invalid/document",
                            "mode": "named",
                            "required_fields": ("fio",),
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",
                                "position": "Должность",
                                "workload": "Занятость",
                                "employment_type": "формат трудоустройства",
                                "format": "Форма",
                                "engagement": "Вовлеченность",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "current_date": "текущая дата",
                                "probation_end": "окончание ИС",

                                "resume": "Резюме",
                                "offer": "Оффер",
                                "employee_card": "Карточка сотрудника",

                                "last_heat": "Дата последней  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",
                                "stack": "Стэк",
                                "project": "Проект",
                                "project_description": "Описание проекта",

                                "manager": "Руководитель",

                                "phone": "Телефон",

                                "welcome_training": "Вэлком тренинг",

                                "salary": "Зарплата-ставка",
                                "social_package": "доступный соц пакет",
                                "salary_changes": "изменения по зп",

                                "children": "дети",
                                "address": "адрес проживания",

                                "telegram_contact": "контакт ТГ",
                                "username": "контакт ТГ",

                                "email": "почта",

                                "birthday": "День рождения",

                                "emergency_contact": "контакт эккстреснгой свзяи",
                            },
                        },
                        # "bot_2_people_birthdays": {
                        #     "name": "bot_2_people_birthdays",
                        #     "url": "https://example.invalid/document",
                        #     "mode": "indexed",
                        #     "required_fields": ("fio",),
                        #     "fields_mapping": {
                        #         "fio": 0,
                        #         "username": 1,
                        #         "birthday": 2,
                        #         "photo_url": 3
                        # }
                        # },
                        # "bot_2_people_work": {
                        #     "name": "bot_2_people_work",
                        #     "url": "https://example.invalid/document",
                        #     "mode": "indexed",
                        #     "required_fields": ("fio",),
                        #     "fields_mapping": {
                        #         "fio": 0,
                        #         "username": 1,
                        #         "start_date": 2,
                        #         "photo_url": 3
                        # }
                        # },
                        # "bot_2_people": {
                        #     "name": "bot_2_people",
                        #     "type" : "mixed",
                        #     "sources": ["bot_2_people_birthdays", "bot_2_people_work"],
                        #     "key_field": "username",
                        #     "field_mapping": {
                        #         "fio" : "bot_2_people_birthdays",
                        #         "username" : "bot_2_people_birthdays",
                        #         "birthday" : "bot_2_people_birthdays",
                        #         "photo_url" : "bot_2_people_birthdays",
                        #         "start_date" : "bot_2_people_work",
                        #     }
                        # },
                        "bot_2_people": {
                            "name": "bot_2_people",
                            "service_account_b64": os.getenv("BOT_2_CREDENTIALS_BASE64", ""),
                            "mode" : "named",
                            "url": "https://example.invalid/document",
                            "fields_mapping": {

                                "fio": "ФИО",
                                "status": "Статус",

                                "position": "Должность",
                                "stack": "Специализация",
                                "zone": "Зона",
                                "risk": "Риск ухода",
                                "comments": "комментарии",

                                "start_date": "дата выхода",
                                "probation_end": "окончание ИС",

                                "employee_card": "Карточка сотрдуника",

                                "last_heat": "Дата посл  тепловой с Заботой",
                                "next_heat": "Дата след тепловой",

                                "last_1to1": "Дата посл 1 to 1 с рук",
                                "next_1to1": "Дата след 1 to 1 с рук",

                                "gender": "пол",

                                "manager": "Руководитель",

                                "phone": "Телефон",

                                "employment_type": "формат трудоустройства",

                                "children": "дети",
                                "address": "Точка",

                            },
                        },

                    },
                    cache_ttl=300,
                )
            ]
        )
        await test_bot_instance.init_plugins()
        await max_test_bot_instance.init_plugins()

        tasks = [
            asyncio.create_task(test_bot_instance.run()), 
            asyncio.create_task(max_test_bot_instance.run()),
        ]

        try:
            await asyncio.gather(*tasks)
        except (asyncio.CancelledError, KeyboardInterrupt):
            logging.info("Shutting down gracefully...")

            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

            await test_bot_instance.shutdown()
            await max_test_bot_instance.shutdown()
            

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Stopped by user.")