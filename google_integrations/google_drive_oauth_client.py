import os
import io
import logging
from typing import List, Dict, Any, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class GoogleDriveOAuthClient:
    """
    Класс для работы с Google Drive API от имени реального пользователя через OAuth 2.0.
    Позволяет создавать файлы, владельцем которых будет сам пользователь, 
    что автоматически решает проблему с квотами.
    """
    
    # Права доступа. Для создания и управления файлами на Диске.
    SCOPES = ['https://www.googleapis.com/auth/drive']

    def __init__(self, client_secret_path: str, token_path: str = 'token.json'):
        """
        :param client_secret_path: Путь к скачанному client_secret.json (OAuth 2.0 Client ID)
        :param token_path: Путь для сохранения токена доступа, чтобы не логиниться каждый раз
        """
        self.client_secret_path = client_secret_path
        self.token_path = token_path
        self._service = self._authenticate()

    def _authenticate(self):
        """Проходит OAuth2 аутентификацию и возвращает ресурс Google Drive API."""
        creds = None
        
        # 1. Проверяем, есть ли уже сохраненный токен от предыдущих авторизаций
        if os.path.exists(self.token_path):
            creds = Credentials.from_authorized_user_file(self.token_path, self.SCOPES)
            
        # 2. Если токена нет или он недействителен, авторизуем пользователя
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("Обновление просроченного токена...")
                creds.refresh(Request())
            else:
                logger.info("Для первого запуска необходимо авторизоваться в окне браузера!")
                # Запускаем локальный веб-сервер на произвольном порту для получения ответа от Google
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.client_secret_path, self.SCOPES)
                creds = flow.run_local_server(port=0)
                
            # 3. Сохраняем полученный токен для будущих запусков
            with open(self.token_path, 'w') as token_file:
                token_file.write(creds.to_json())
                
        try:
            service = build('drive', 'v3', credentials=creds)
            logger.info("Успешная аутентификация пользователя через OAuth!")
            return service
        except Exception as e:
            logger.error(f"Ошибка создания сервиса API: {e}")
            raise

    def create_spreadsheet(self, name: str, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Создание новой пустой Google Таблицы.
        Владельцем таблицы станет тот пользователь, который авторизовался в браузере.
        """
        return self._create_file(name, 'application/vnd.google-apps.spreadsheet', parent_id)

    def create_document(self, name: str, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Создание нового пустого Google Документа.
        """
        return self._create_file(name, 'application/vnd.google-apps.document', parent_id)

    def _create_file(self, name: str, mime_type: str, parent_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Внутренний унифицированный метод создания файлов."""
        try:
            file_metadata = {
                'name': name,
                'mimeType': mime_type
            }
            if parent_id:
                file_metadata['parents'] = [parent_id]

            file = self._service.files().create(
                body=file_metadata,
                fields='id, name, mimeType'
            ).execute()
            
            # Поскольку файл создается от лица пользователя, проблема с квотами сервисного аккаунта исключена
            logger.info(f"Файл '{name}' успешно создан, ID: {file.get('id')}")
            return file
        except HttpError as error:
            logger.error(f"Ошибка при создании файла: {error}")
            return None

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
    # ПРИМЕР ИСПОЛЬЗОВАНИЯ (OAuth 2.0 ТОЧКА ВХОДА)
    # ==========================================
    from dotenv import load_dotenv
    load_dotenv()
    
    # Путь к нашему Client Secret JSON (тип: OAuth 2.0 Web Client / Desktop App)
    CLIENT_SECRET_FILE = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET")
    
    if not CLIENT_SECRET_FILE or not os.path.exists(CLIENT_SECRET_FILE):
        logger.error(f"Ключ OAuth2 не найден. Проверьте GOOGLE_OAUTH_CLIENT_SECRET в .env: {CLIENT_SECRET_FILE}")
    else:
        try:
            # При инициализации клиента, если токена token.json нет, 
            # откроется браузер, где нужно будет выбрать свой Google аккаунт 
            # и дать разрешение (Выдать доступ к Google Drive).
            client = GoogleDriveOAuthClient(client_secret_path=CLIENT_SECRET_FILE)
            
            # Ваша расшаренная папка "CRM" на личном хранилище
            # Файлы будут сохраняться в неё и место будет учитываться на вашем Google Диске!
            parent_id = os.getenv("GOOGLE_DRIVE_PARENT_ID")

            if not parent_id:
                logger.error("Параметр GOOGLE_DRIVE_PARENT_ID не задан в .env файле.")
                exit(1)

            print("\nНачинаем создание файлов...")
            
            # 1. Создание Google Документа 
            # (от имени авторизованного через браузер пользователя)
            doc = client.create_document("Первый User-Auth Документ", parent_id=parent_id)
            if doc:
                print(f"✅ Документ '{doc.get('name')}' успешно создан! ID: {doc.get('id')}")

            # 2. Создание Google Таблицы
            sheet = client.create_spreadsheet("Первая User-Auth Таблица", parent_id=parent_id)
            if sheet:
                print(f"✅ Таблица '{sheet.get('name')}' успешно создана! ID: {sheet.get('id')}")

        except Exception as e:
            logger.error(f"Произошла ошибка при тестировании OAuth: {e}")
