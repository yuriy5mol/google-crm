import json
import logging
from typing import List, Any, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class GoogleSheetsClient:
    """
    Класс для выполнения CRUD операций в Google Таблицах.
    """
    
    # Необходимые области доступа для работы с таблицами
    SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

    def __init__(self, credentials_path: str, spreadsheet_id: str):
        """
        Инициализация клиента.
        
        :param credentials_path: Путь к JSON-файлу с ключом сервисного аккаунта.
        :param spreadsheet_id: Идентификатор Google Таблицы (находится в URL).
        """
        self.credentials_path = credentials_path
        self.spreadsheet_id = spreadsheet_id
        self._service = self._authenticate()
        
    def _authenticate(self):
        """Аутентификация и создание сервиса с использованием сервисного аккаунта."""
        try:
            creds = service_account.Credentials.from_service_account_file(
                self.credentials_path, 
                scopes=self.SCOPES
            )
            service = build('sheets', 'v4', credentials=creds)
            logger.info("Успешная аутентификация в Google API.")
            return service
        except Exception as e:
            logger.error(f"Ошибка аутентификации: {e}")
            raise

    def get_sheet_data(self, range_name: str) -> Optional[List[List[Any]]]:
        """
        READ: Чтение данных из указанного диапазона таблицы.
        
        :param range_name: Диапазон (например, 'Sheet1!A1:D10' или просто 'Sheet1' для всего листа).
        :return: Двумерный список со значениями ячеек, либо None в случае ошибки/пустоты.
        """
        try:
            sheet = self._service.spreadsheets()
            result = sheet.values().get(
                spreadsheetId=self.spreadsheet_id,
                range=range_name
            ).execute()
            values = result.get('values', [])
            
            if not values:
                logger.info(f"Диапазон {range_name} пуст.")
                return []
            
            return values
        except HttpError as err:
            logger.error(f"Ошибка чтения данных: {err}")
            return None

    def append_data(self, range_name: str, values: List[List[Any]]) -> dict:
        """
        CREATE/APPEND: Добавление новых строк данных в таблицу.
        
        :param range_name: Диапазон для поиска таблицы (обычно имя листа, например, 'Sheet1').
        :param values: Двумерный список со значениями для добавления.
        :return: Ответ от Google API.
        """
        try:
            body = {
                'values': values
            }
            sheet = self._service.spreadsheets()
            result = sheet.values().append(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='RAW',
                body=body
            ).execute()
            
            logger.info(f"Добавлено ячеек: {result.get('updates').get('updatedCells')}.")
            return result
        except HttpError as err:
            logger.error(f"Ошибка при добавлении данных: {err}")
            return {}

    def update_data(self, range_name: str, values: List[List[Any]]) -> dict:
        """
        UPDATE: Обновление (перезапись) данных в указанном диапазоне.
        
        :param range_name: Диапазон для замены (например, 'Sheet1!A1:B2').
        :param values: Двумерный список новых значений.
        :return: Ответ от Google API.
        """
        try:
            body = {
                'values': values
            }
            sheet = self._service.spreadsheets()
            result = sheet.values().update(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                valueInputOption='RAW',
                body=body
            ).execute()
            
            logger.info(f"Обновлено ячеек: {result.get('updatedCells')}.")
            return result
        except HttpError as err:
            logger.error(f"Ошибка при обновлении данных: {err}")
            return {}

    def clear_data(self, range_name: str) -> dict:
        """
        DELETE/CLEAR: Очистка значений в указанном диапазоне.
        
        :param range_name: Диапазон для очистки (например, 'Sheet1!A2:D100').
        :return: Ответ от Google API.
        """
        try:
            sheet = self._service.spreadsheets()
            result = sheet.values().clear(
                spreadsheetId=self.spreadsheet_id,
                range=range_name,
                body={}
            ).execute()
            
            logger.info(f"Очищен диапазон: {result.get('clearedRange')}.")
            return result
        except HttpError as err:
            logger.error(f"Ошибка при очистке данных: {err}")
            return {}

    def get_sheet_id(self, sheet_name: str) -> Optional[int]:
        """
        Получение числового ID листа по его названию.
        """
        try:
            sheet_metadata = self._service.spreadsheets().get(
                spreadsheetId=self.spreadsheet_id
            ).execute()
            sheets = sheet_metadata.get('sheets', '')
            for sheet in sheets:
                if sheet.get('properties', {}).get('title') == sheet_name:
                    return sheet.get('properties', {}).get('sheetId')
            return None
        except HttpError as err:
            logger.error(f"Ошибка получения свойств таблицы: {err}")
            return None

    def batch_update(self, requests: list) -> dict:
        """
        Выполнение пакета запросов (форматирование, объединение и т.д.)
        """
        try:
            body = {
                'requests': requests
            }
            response = self._service.spreadsheets().batchUpdate(
                spreadsheetId=self.spreadsheet_id,
                body=body
            ).execute()
            logger.info("Успешно выполнено форматирование/batch_update.")
            return response
        except HttpError as err:
            logger.error(f"Ошибка при выполнении batch_update: {err}")
            return {}


if __name__ == "__main__":
    # ==========================================
    # ПРИМЕР ИСПОЛЬЗОВАНИЯ И ПРОВЕРКА (ТОЧКА ВХОДА)
    # ==========================================
    
    import os
    from dotenv import load_dotenv
    load_dotenv()

    # 1. Путь к вашему json файлу ключа
    CREDENTIALS_JSON = os.getenv("GOOGLE_CREDENTIALS_PATH")
    
    # 2. ID вашей Google Таблицы 
    # (Длинный набор символов из URL таблицы, между /d/ и /edit)
    SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
    
    # 3. Укажите название листа (или конкретный диапазон, например 'Лист1' или 'Sheet1')
    SHEET_NAME = "Лист1"
    
    if not CREDENTIALS_JSON or not os.path.exists(CREDENTIALS_JSON):
        logger.error(f"Файл ключей сервисного аккаунта не найден. Проверьте GOOGLE_CREDENTIALS_PATH в .env! Путь: {CREDENTIALS_JSON}")
    elif not SPREADSHEET_ID:
        logger.warning("Пожалуйста, добавьте SPREADSHEET_ID в ваш .env файл!")
    else:
        # Инициализируем клиент
        try:
            client = GoogleSheetsClient(
                credentials_path=CREDENTIALS_JSON,
                spreadsheet_id=SPREADSHEET_ID
            )
            
            # Чтение всех ячеек с листа
            logger.info(f"Читаем все ячейки из {SHEET_NAME}...")
            data = client.get_sheet_data(range_name=SHEET_NAME)
            
            # Вывод всех ячеек в консоль для проверки
            if data:
                print(f"\n--- Данные из таблицы (Лист: {SHEET_NAME}) ---")
                for row_idx, row in enumerate(data):
                    print(f"Строка {row_idx + 1}: {row}")
                print("---------------------------------------------")
            else:
                print("\nТаблица пуста или в ней нет данных.")
                
            # Пример того как можно вызывать другие модули:
            # client.append_data(SHEET_NAME, [["Новая запись 1", "Новая запись 2"], ["Новая запись 3", "Новая запись 4"]])
            # client.update_data(f"{SHEET_NAME}!A9:B10", [["Обновлено 1", "Обновлено 2"], ["Обновлено 3", "Обновлено 4"]])
            # client.clear_data(f"{SHEET_NAME}!A8:B9")

        except Exception as e:
            logger.error(f"Произошла ошибка при тестировании модуля: {e}")
