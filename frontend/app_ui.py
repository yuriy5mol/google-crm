import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
import json
import os
import sys
import webbrowser
import threading

# Добавляем корневую директорию для импорта интеграций
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from google_integrations.google_drive_oauth_client import GoogleDriveOAuthClient
from google_integrations.google_sheets_client import GoogleSheetsClient

API_URL = "http://127.0.0.1:8000"
SETTINGS_FILE = os.path.join(os.path.dirname(__file__), 'settings.json')

class CRMApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Google CRM - Mini Backend MVP")
        self.root.geometry("850x650")

        self.style = ttk.Style()
        self.style.theme_use('clam')

        self.settings = self.load_settings()
        self.create_menu()

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.clients_tab = ttk.Frame(self.notebook)
        self.deals_tab = ttk.Frame(self.notebook)
        self.tasks_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.clients_tab, text="Клиенты")
        self.notebook.add(self.deals_tab, text="Сделки")
        self.notebook.add(self.tasks_tab, text="Задачи")

        self._setup_clients_tab()
        self._setup_deals_tab()
        self._setup_tasks_tab()

        self.load_all_data()

    def create_menu(self):
        menubar = tk.Menu(self.root)
        
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_command(label="Google API Настройки", command=self.open_settings)
        menubar.add_cascade(label="⚙️ Настройки", menu=settings_menu)
        
        self.root.config(menu=menubar)

    def load_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {"oauth_json": "", "service_json": "", "folder_id": ""}

    def save_settings(self, new_settings):
        self.settings.update(new_settings)
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.settings, f, ensure_ascii=False, indent=2)

    def open_settings(self):
        top = tk.Toplevel(self.root)
        top.title("Настройки Google API")
        top.geometry("600x250")
        
        # OAuth JSON (Drive)
        tk.Label(top, text="OAuth Client Secret (Drive):").grid(row=0, column=0, sticky='w', padx=5, pady=5)
        oauth_ent = tk.Entry(top, width=40)
        oauth_ent.insert(0, self.settings.get("oauth_json", ""))
        oauth_ent.grid(row=0, column=1, padx=5, pady=5)
        def browse_oauth():
            p = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
            if p:
                oauth_ent.delete(0, tk.END)
                oauth_ent.insert(0, p)
        ttk.Button(top, text="Выбрать...", command=browse_oauth).grid(row=0, column=2, padx=5)

        # Service Account JSON (Sheets)
        tk.Label(top, text="Service Account (Sheets):").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        svc_ent = tk.Entry(top, width=40)
        svc_ent.insert(0, self.settings.get("service_json", ""))
        svc_ent.grid(row=1, column=1, padx=5, pady=5)
        def browse_svc():
            p = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
            if p:
                svc_ent.delete(0, tk.END)
                svc_ent.insert(0, p)
        ttk.Button(top, text="Выбрать...", command=browse_svc).grid(row=1, column=2, padx=5)

        # Folder ID
        tk.Label(top, text="Google Drive Folder ID:").grid(row=2, column=0, sticky='w', padx=5, pady=5)
        folder_ent = tk.Entry(top, width=40)
        folder_ent.insert(0, self.settings.get("folder_id", ""))
        folder_ent.grid(row=2, column=1, padx=5, pady=5)
        def paste_folder():
            try:
                folder_ent.insert(tk.INSERT, self.root.clipboard_get())
            except tk.TclError:
                pass
        ttk.Button(top, text="Вставить", command=paste_folder).grid(row=2, column=2, padx=5)

        # Save Button
        def do_save():
            self.save_settings({
                "oauth_json": oauth_ent.get().strip(),
                "service_json": svc_ent.get().strip(),
                "folder_id": folder_ent.get().strip()
            })
            messagebox.showinfo("Успех", "Настройки сохранены!")
            top.destroy()
            
        ttk.Button(top, text="Сохранить", command=do_save).grid(row=3, column=1, pady=20)

    # ==========================
    # EXPORT LOGIC
    # ==========================
    def get_treeview_data(self, tree: ttk.Treeview):
        cols = tree["columns"]
        data = [list(cols)] # Строка заголовков
        for child in tree.get_children():
            data.append(list(tree.item(child)["values"]))
        return data

    def export_to_google(self, tab_name: str, tree: ttk.Treeview):
        oauth_json = self.settings.get("oauth_json")
        service_json = self.settings.get("service_json")
        folder_id = self.settings.get("folder_id")
        
        if not oauth_json or not service_json or not folder_id:
            messagebox.showwarning("Ошибка", "Заполните настройки Google API (Шестеренка) перед выгрузкой!")
            return

        data = self.get_treeview_data(tree)
        if len(data) <= 1:
            messagebox.showinfo("Инфо", "Нет данных для выгрузки")
            return
            
        # Показываем окно загрузки
        progress_win = tk.Toplevel(self.root)
        progress_win.title("Экспорт...")
        progress_win.geometry("300x100")
        tk.Label(progress_win, text="Пожалуйста, подождите.\nИдет выгрузка в Google Drive...", pady=20).pack()
        progress_win.update()

        def background_export():
            try:
                # 1. OAuth Driven Create
                token_path = os.path.join(os.path.dirname(__file__), 'token.json')
                drive_client = GoogleDriveOAuthClient(client_secret_path=oauth_json, token_path=token_path)
                
                sheet_result = drive_client.create_spreadsheet(name=f"CRM Отчет - {tab_name}", parent_id=folder_id)
                if not sheet_result:
                    raise Exception("Не удалось создать таблицу через Drive API. Проверьте логи.")
                    
                spreadsheet_id = sheet_result.get('id')
                
                # 2. Service Account Driven Write
                # Лист по умолчанию обычно "Sheet1" или "Лист1" (в зависимости от локали аккаунта создателя)
                # Поскольку мы создаем пустую таблицу, Google API стерпит запись по диапазону `A1` без указания листа
                sheets_client = GoogleSheetsClient(credentials_path=service_json, spreadsheet_id=spreadsheet_id)
                
                # Записываем массив данных
                sheets_client.append_data("A1", data)
                
                # Добавляем крутое визуальное форматирование отчета
                num_cols = len(data[0]) if data else 1
                batch_requests = [
                    # 1. Шапка таблицы (жирный белый текст, темно-синий фон, выравнивание по центру)
                    {
                        "repeatCell": {
                            "range": {
                                "sheetId": 0,
                                "startRowIndex": 0,
                                "endRowIndex": 1,
                                "startColumnIndex": 0,
                                "endColumnIndex": num_cols
                            },
                            "cell": {
                                "userEnteredFormat": {
                                    "backgroundColor": {"red": 0.1, "green": 0.2, "blue": 0.4},
                                    "textFormat": {
                                        "foregroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                                        "bold": True,
                                        "fontSize": 11
                                    },
                                    "horizontalAlignment": "CENTER",
                                }
                            },
                            "fields": "userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)"
                        }
                    },
                    # 2. Закрепление шапки при скролле (чтобы она не уезжала вниз)
                    {
                        "updateSheetProperties": {
                            "properties": {
                                "sheetId": 0,
                                "gridProperties": {
                                    "frozenRowCount": 1
                                }
                            },
                            "fields": "gridProperties.frozenRowCount"
                        }
                    },
                    # 3. Границы вокруг всех ячеек для читаемости (светло-серые)
                    {
                        "updateBorders": {
                            "range": {
                                "sheetId": 0,
                                "startRowIndex": 0,
                                "endRowIndex": len(data),
                                "startColumnIndex": 0,
                                "endColumnIndex": num_cols
                            },
                            "top": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}},
                            "bottom": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}},
                            "left": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}},
                            "right": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}},
                            "innerHorizontal": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}},
                            "innerVertical": {"style": "SOLID", "width": 1, "color": {"red": 0.8, "green": 0.8, "blue": 0.8}}
                        }
                    },
                    # 4. Автоматический подбор ширины всех колонок (чтобы весь текст влазил)
                    {
                        "autoResizeDimensions": {
                            "dimensions": {
                                "sheetId": 0,
                                "dimension": "COLUMNS",
                                "startIndex": 0,
                                "endIndex": num_cols
                            }
                        }
                    }
                ]
                sheets_client.batch_update(batch_requests)
                
                # Закрываем окошко загрузки и предлагаем открыть браузер
                self.root.after(0, lambda: progress_win.destroy())
                self.root.after(0, lambda: self.show_export_success(spreadsheet_id, tab_name))

            except Exception as e:
                self.root.after(0, lambda: progress_win.destroy())
                self.root.after(0, lambda e=e: messagebox.showerror("Ошибка выгрузки", str(e)))

        threading.Thread(target=background_export, daemon=True).start()

    def show_export_success(self, spreadsheet_id: str, tab_name: str):
        url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
        top = tk.Toplevel(self.root)
        top.title("Отчет готов!")
        top.geometry("350x150")
        
        tk.Label(top, text=f"Отчет '{tab_name}' успешно выгружен!", font=("Arial", 12)).pack(pady=15)
        
        def open_browser():
            webbrowser.open(url)
            top.destroy()
            
        ttk.Button(top, text="🌐 Открыть в браузере", command=open_browser).pack(pady=5)
        ttk.Button(top, text="Закрыть", command=top.destroy).pack()

    # ==========================
    # DATA LOADING
    # ==========================
    def load_all_data(self):
        self.load_clients()
        self.load_deals()
        self.load_tasks()

    # --- CLIENTS ---
    def _setup_clients_tab(self):
        frame = ttk.Frame(self.clients_tab, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="Создать", command=self.open_create_client).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Архивировать", command=self.archive_client).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Обновить", command=self.load_clients).pack(side=tk.LEFT, padx=2)
        
        # Кнопка Экспорта
        ttk.Button(btn_frame, text="📊 Выгрузить отчет", command=lambda: self.export_to_google("Клиенты", self.tree_clients)).pack(side=tk.RIGHT, padx=2)

        columns = ("id", "name", "phone", "email", "status")
        self.tree_clients = ttk.Treeview(frame, columns=columns, show="headings")
        for col in columns:
            self.tree_clients.heading(col, text=col.capitalize())
            self.tree_clients.column(col, width=100)
        self.tree_clients.pack(fill=tk.BOTH, expand=True)

    def load_clients(self):
        try:
            resp = requests.get(f"{API_URL}/clients/")
            if resp.status_code == 200:
                self.tree_clients.delete(*self.tree_clients.get_children())
                for c in resp.json():
                    self.tree_clients.insert('', tk.END, values=(c['id'], c['name'], c['phone'], c['email'], c['status']))
        except requests.exceptions.ConnectionError:
            pass

    def open_create_client(self):
        top = tk.Toplevel(self.root)
        top.title("Новый клиент")
        
        tk.Label(top, text="Имя:").grid(row=0, column=0)
        name_ent = tk.Entry(top)
        name_ent.grid(row=0, column=1)

        tk.Label(top, text="Телефон:").grid(row=1, column=0)
        phone_ent = tk.Entry(top)
        phone_ent.grid(row=1, column=1)

        tk.Label(top, text="Email:").grid(row=2, column=0)
        email_ent = tk.Entry(top)
        email_ent.grid(row=2, column=1)

        def save():
            data = {"name": name_ent.get(), "phone": phone_ent.get(), "email": email_ent.get(), "status": "active"}
            resp = requests.post(f"{API_URL}/clients/", json=data)
            if resp.status_code == 200:
                self.load_clients()
                top.destroy()
            else:
                messagebox.showerror("Ошибка", "Не удалось создать клиента")

        ttk.Button(top, text="Сохранить", command=save).grid(row=3, columnspan=2, pady=10)

    def archive_client(self):
        selected = self.tree_clients.selection()
        if not selected:
            return
        client_id = self.tree_clients.item(selected[0])['values'][0]
        resp = requests.delete(f"{API_URL}/clients/{client_id}")
        if resp.status_code == 200:
            self.load_clients()

    # --- DEALS ---
    def _setup_deals_tab(self):
        frame = ttk.Frame(self.deals_tab, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="Создать сделку", command=self.open_create_deal).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Выиграна", command=lambda: self.update_deal_status("won")).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Проиграна", command=lambda: self.update_deal_status("lost")).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Удалить", command=self.delete_deal).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Обновить", command=self.load_deals).pack(side=tk.LEFT, padx=2)
        
        # Кнопка Экспорта
        ttk.Button(btn_frame, text="📊 Выгрузить отчет", command=lambda: self.export_to_google("Сделки", self.tree_deals)).pack(side=tk.RIGHT, padx=2)

        columns = ("id", "client_id", "title", "amount", "status")
        self.tree_deals = ttk.Treeview(frame, columns=columns, show="headings")
        for col in columns:
            self.tree_deals.heading(col, text=col.capitalize())
            self.tree_deals.column(col, width=100)
        self.tree_deals.pack(fill=tk.BOTH, expand=True)

    def load_deals(self):
        try:
            resp = requests.get(f"{API_URL}/deals/")
            if resp.status_code == 200:
                self.tree_deals.delete(*self.tree_deals.get_children())
                for d in resp.json():
                    self.tree_deals.insert('', tk.END, values=(d['id'], d['client_id'], d['title'], d['amount'], d['status']))
        except:
            pass

    def open_create_deal(self):
        top = tk.Toplevel(self.root)
        top.title("Новая сделка")
        
        tk.Label(top, text="Название:").grid(row=0, column=0)
        title_ent = tk.Entry(top)
        title_ent.grid(row=0, column=1)

        tk.Label(top, text="Сумма:").grid(row=1, column=0)
        amount_ent = tk.Entry(top)
        amount_ent.grid(row=1, column=1)
        
        tk.Label(top, text="Клиент (выберите):").grid(row=2, column=0)
        client_combo = ttk.Combobox(top, state="readonly")
        client_combo.grid(row=2, column=1)
        
        clients = []
        try:
            resp = requests.get(f"{API_URL}/clients/")
            if resp.status_code == 200:
                clients = resp.json()
                client_combo['values'] = [f"{c['id']} - {c['name']}" for c in clients if c['status'] != 'archived']
        except:
            pass

        def save():
            client_id = None
            if client_combo.get():
                client_id = int(client_combo.get().split(' - ')[0])
            
            try:
                amt = float(amount_ent.get())
            except ValueError:
                amt = 0.0

            data = {"title": title_ent.get(), "amount": amt, "client_id": client_id, "status": "new"}
            resp = requests.post(f"{API_URL}/deals/", json=data)
            if resp.status_code == 200:
                self.load_deals()
                top.destroy()

        ttk.Button(top, text="Сохранить", command=save).grid(row=3, columnspan=2, pady=10)
        
    def update_deal_status(self, status):
        selected = self.tree_deals.selection()
        if not selected:
            return
        deal_id = self.tree_deals.item(selected[0])['values'][0]
        requests.put(f"{API_URL}/deals/{deal_id}", json={"status": status})
        self.load_deals()

    def delete_deal(self):
        selected = self.tree_deals.selection()
        if not selected:
            return
        deal_id = self.tree_deals.item(selected[0])['values'][0]
        requests.delete(f"{API_URL}/deals/{deal_id}")
        self.load_deals()

    # --- TASKS ---
    def _setup_tasks_tab(self):
        frame = ttk.Frame(self.tasks_tab, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="Создать задачу", command=self.open_create_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Отметить выполненной", command=lambda: self.update_task_done(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Удалить", command=self.delete_task).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Обновить", command=self.load_tasks).pack(side=tk.LEFT, padx=2)
        
        # Кнопка Экспорта
        ttk.Button(btn_frame, text="📊 Выгрузить отчет", command=lambda: self.export_to_google("Задачи", self.tree_tasks)).pack(side=tk.RIGHT, padx=2)

        columns = ("id", "client_id", "title", "is_done")
        self.tree_tasks = ttk.Treeview(frame, columns=columns, show="headings")
        for col in columns:
            self.tree_tasks.heading(col, text=col.capitalize())
            self.tree_tasks.column(col, width=100)
        self.tree_tasks.pack(fill=tk.BOTH, expand=True)

    def load_tasks(self):
        try:
            resp = requests.get(f"{API_URL}/tasks/")
            if resp.status_code == 200:
                self.tree_tasks.delete(*self.tree_tasks.get_children())
                for t in resp.json():
                    status = "✅" if t.get('is_done') else "❌"
                    self.tree_tasks.insert('', tk.END, values=(t['id'], t['client_id'], t['title'], status))
        except:
            pass

    def open_create_task(self):
        top = tk.Toplevel(self.root)
        top.title("Новая задача")
        
        tk.Label(top, text="Описание:").grid(row=0, column=0)
        title_ent = tk.Entry(top)
        title_ent.grid(row=0, column=1)

        tk.Label(top, text="Клиент:").grid(row=1, column=0)
        client_combo = ttk.Combobox(top, state="readonly", width=30)
        client_combo.grid(row=1, column=1)
        
        clients = []
        try:
            resp = requests.get(f"{API_URL}/clients/")
            if resp.status_code == 200:
                clients = resp.json()
                client_combo['values'] = [f"{c['id']} - {c['name']}" for c in clients if c['status'] != 'archived']
        except:
            pass

        def save():
            client_id = None
            if client_combo.get():
                client_id = int(client_combo.get().split(' - ')[0])
            
            data = {"title": title_ent.get(), "client_id": client_id, "is_done": 0}
            resp = requests.post(f"{API_URL}/tasks/", json=data)
            if resp.status_code == 200:
                self.load_tasks()
                top.destroy()

        ttk.Button(top, text="Сохранить", command=save).grid(row=3, columnspan=2, pady=10)

    def update_task_done(self, done_val):
        selected = self.tree_tasks.selection()
        if not selected:
            return
        task_id = self.tree_tasks.item(selected[0])['values'][0]
        requests.put(f"{API_URL}/tasks/{task_id}", json={"is_done": done_val})
        self.load_tasks()
        
    def delete_task(self):
        selected = self.tree_tasks.selection()
        if not selected:
            return
        task_id = self.tree_tasks.item(selected[0])['values'][0]
        requests.delete(f"{API_URL}/tasks/{task_id}")
        self.load_tasks()


if __name__ == "__main__":
    root = tk.Tk()
    app = CRMApp(root)
    root.mainloop()
