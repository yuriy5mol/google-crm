import os
import io
import logging
from typing import List, Dict, Any, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class GoogleDriveClient:
    """
    Класс для выполнения CRUD операций в Google Drive.
    """
    
    # Необходимые области доступа для работы с Google Drive (полный доступ)
    SCOPES = ['https://www.googleapis.com/auth/drive']

    def __init__(self, credentials_path: str):
        """
        Инициализация клиента.
        
        :param credentials_path: Путь к JSON-файлу с ключом сервисного аккаунта.
        """
        self.credentials_path = credentials_path
        self._service = self._authenticate()
        
    def _authenticate(self):
        """Аутентификация и создание сервиса с использованием сервисного аккаунта."""
        try:
            creds = service_account.Credentials.from_service_account_file(
                self.credentials_path, 
                scopes=self.SCOPES
            )
            service = build('drive', 'v3', credentials=creds)
            logger.info("Успешная аутентификация в Google Drive API.")
            return service
        except Exception as e:
            logger.error(f"Ошибка аутентификации: {e}")
            raise

    def list_files(self, folder_id: Optional[str] = None, page_size: int = 100) -> List[Dict[str, Any]]:
        """
        READ: Получение списка файлов.
        
        :param folder_id: ID папки (если указано, вернет файлы только из этой папки).
        :param page_size: Максимальное количество файлов для возврата.
        :return: Список файлов с метаданными.
        """
        try:
            query = "trashed = false"
            if folder_id:
                query += f" and '{folder_id}' in parents"
                
            results = self._service.files().list(
                q=query,
                pageSize=page_size,
                fields="nextPageToken, files(id, name, mimeType, parents)"
            ).execute()
            
            items = results.get('files', [])
            logger.info(f"Найдено {len(items)} файлов.")
            return items
        except HttpError as error:
            logger.error(f"Ошибка при получении списка файлов: {error}")
            return []

    def create_folder(self, folder_name: str, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        CREATE: Создание новой папки.
        
        :param folder_name: Имя папки.
        :param parent_id: ID родительской папки (опционально).
        :return: Метаданные созданной папки или None в случае ошибки.
        """
        try:
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder'
            }
            if parent_id:
                file_metadata['parents'] = [parent_id]

            file = self._service.files().create(
                body=file_metadata,
                fields='id, name'
            ).execute()
            
            logger.info(f"Папка '{folder_name}' успешно создана, ID: {file.get('id')}")
            return file
        except HttpError as error:
            logger.error(f"Ошибка при создании папки: {error}")
            return None

    def create_spreadsheet(self, name: str, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        CREATE: Создание пустой Google Таблицы (Spreadsheet).
        
        :param name: Имя таблицы.
        :param parent_id: ID родительской папки (опционально).
        :return: Метаданные созданной таблицы или None в случае ошибки.
        """
        try:
            file_metadata = {
                'name': name,
                'mimeType': 'application/vnd.google-apps.spreadsheet'
            }
            if parent_id:
                file_metadata['parents'] = [parent_id]

            file = self._service.files().create(
                body=file_metadata,
                fields='id, name, mimeType'
            ).execute()
            
            logger.info(f"Таблица '{name}' успешно создана, ID: {file.get('id')}")
            return file
        except HttpError as error:
            logger.error(f"Ошибка при создании таблицы: {error}")
            return None

    def upload_file(self, file_path: str, file_name: Optional[str] = None, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        CREATE: Загрузка файла на Google Drive.
        
        :param file_path: Локальный путь к файлу.
        :param file_name: Как назвать файл на Диске (по умолчанию оригинальное имя).
        :param parent_id: ID родительской папки куда загрузить.
        :return: Метаданные загруженного файла или None.
        """
        try:
            if not os.path.exists(file_path):
                logger.error(f"Файл по пути {file_path} не найден.")
                return None

            name = file_name if file_name else os.path.basename(file_path)
            
            file_metadata = {'name': name}
            if parent_id:
                file_metadata['parents'] = [parent_id]

            # Используем resumable upload для избежания таймаутов
            media = MediaFileUpload(file_path, resumable=True)

            file = self._service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id, name'
            ).execute()
            
            logger.info(f"Файл '{name}' успешно загружен, ID: {file.get('id')}")
            return file
        except HttpError as error:
            logger.error(f"Ошибка при загрузке файла: {error}")
            return None
            
    def download_file(self, file_id: str, local_path: str) -> bool:
        """
        READ (Download): Скачивание файла с Google Drive.
        
        :param file_id: ID файла на Диске.
        :param local_path: Путь, куда сохранить файл.
        :return: True если успешно, False если ошибка.
        """
        try:
            request = self._service.files().get_media(fileId=file_id)
            fh = io.FileIO(local_path, 'wb')
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while done is False:
                status, done = downloader.next_chunk()
                logger.info(f"Скачивание: {int(status.progress() * 100)}%")
            logger.info(f"Файл успешно сохранен по пути {local_path}")
            return True
        except HttpError as error:
            logger.error(f"Ошибка при скачивании файла: {error}")
            return False

    def delete_file(self, file_id: str) -> bool:
        """
        DELETE: Удаление файла или папки по ID.
        
        :param file_id: ID файла/папки.
        :return: True при успешном удалении, иначе False.
        """
        try:
            self._service.files().delete(fileId=file_id).execute()
            logger.info(f"Файл/папка с ID {file_id} успешно удален(а).")
            return True
        except HttpError as error:
            logger.error(f"Ошибка при удалении файла: {error}")
            return False


if __name__ == "__main__":
    # ==========================================
    # ПРИМЕР ИСПОЛЬЗОВАНИЯ И ПРОВЕРКА (ТОЧКА ВХОДА)
    # ==========================================
    
    from dotenv import load_dotenv
    load_dotenv()

    # Путь к JSON ключу сервисного аккаунта, который лежит в корне
    CREDENTIALS_JSON = os.getenv("GOOGLE_CREDENTIALS_PATH")
    
    # Инициализируем клиент
    try:
        if not CREDENTIALS_JSON or not os.path.exists(CREDENTIALS_JSON):
            logger.warning(f"Файл ключей сервисного аккаунта не найден. Проверьте GOOGLE_CREDENTIALS_PATH в .env! Текущий путь: {CREDENTIALS_JSON}")
        else:
            client = GoogleDriveClient(credentials_path=CREDENTIALS_JSON)
            
            # Тестовый запуск: Чтение всех файлов
            logger.info("Запрашиваем список файлов (до 100) доступных сервисному аккаунту...")
            files = client.list_files()
            
            if files:
                print("\n--- Найденные файлы на Google Drive (Доступные сервисному аккаунту) ---")
                for fn in files:
                    file_type = "Папка" if fn.get('mimeType') == 'application/vnd.google-apps.folder' else "Файл "
                    print(f"[{file_type}] Имя: {fn.get('name')} | ID: {fn.get('id')}")
                print("----------------------------------------------------------------------")
            else:
                print("\nНа Google Drive сервисного аккаунта пока нет файлов или к ним нет доступа.")

            parent_id = os.getenv("GOOGLE_DRIVE_PARENT_ID")
            
            if not parent_id:
                logger.error("Параметр GOOGLE_DRIVE_PARENT_ID не задан в .env файле.")
                
            # Пример: Создание папки
            # new_folder = client.create_folder("Тестовая папка из Python", parent_id)
            # if new_folder:
            #     print(f"\nСоздана папка: {new_folder.get('name')} (ID: {new_folder.get('id')})")

            # Пример: Создание гугл таблицы в той же тестовой паке (или в CRM папке)
            new_sheet = client.create_spreadsheet("Тестовая таблица из Python", parent_id)
            if new_sheet:
                print(f"Создана гугл таблица: {new_sheet.get('name')} (ID: {new_sheet.get('id')})")

    except Exception as e:
        logger.error(f"Произошла ошибка при тестировании модуля: {e}")
