import sqlite3
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class CRMDatabase:
    def __init__(self, db_path: str = "crm_db.sqlite"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        # check_same_thread=False allows us to use it in FastAPI across different routes.
        # using row_factory to get dict-like rows.
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        logger.info("Initializing database schemas...")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Clients table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT,
                    email TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Deals table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS deals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER,
                    title TEXT NOT NULL,
                    amount REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'new',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients (id) ON DELETE SET NULL
                )
            """)
            # Tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER,
                    deal_id INTEGER,
                    title TEXT NOT NULL,
                    description TEXT,
                    is_done INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients (id) ON DELETE CASCADE,
                    FOREIGN KEY (deal_id) REFERENCES deals (id) ON DELETE CASCADE
                )
            """)
            conn.commit()

    # --- CLIENTS CRUD ---
    def create_client(self, client: Dict[str, Any]) -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO clients (name, phone, email, status) VALUES (?, ?, ?, ?)",
                (client['name'], client.get('phone'), client.get('email'), client.get('status', 'active'))
            )
            conn.commit()
            return self.get_client(cursor.lastrowid)

    def get_client(self, client_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM clients WHERE id = ?", (client_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def search_clients(self, query: str = None, status: str = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM clients WHERE 1=1"
            params = []
            if query:
                sql += " AND (name LIKE ? OR email LIKE ? OR phone LIKE ?)"
                like_term = f"%{query}%"
                params.extend([like_term, like_term, like_term])
            if status:
                sql += " AND status = ?"
                params.append(status)
            cursor.execute(sql, tuple(params))
            return [dict(row) for row in cursor.fetchall()]

    def update_client(self, client_id: int, update_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        client = self.get_client(client_id)
        if not client: return None

        fields = []
        params = []
        for k, v in update_data.items():
            if v is not None:
                fields.append(f"{k} = ?")
                params.append(v)
        
        if not fields: return client
        
        sql = f"UPDATE clients SET {', '.join(fields)} WHERE id = ?"
        params.append(client_id)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            conn.commit()
        return self.get_client(client_id)

    def delete_client(self, client_id: int) -> bool:
        # Soft delete: updating the status to "archived"
        return self.update_client(client_id, {"status": "archived"}) is not None

    # --- DEALS CRUD ---
    def create_deal(self, deal: Dict[str, Any]) -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO deals (client_id, title, amount, status) VALUES (?, ?, ?, ?)",
                (deal.get('client_id'), deal['title'], deal['amount'], deal.get('status', 'new'))
            )
            conn.commit()
            return self.get_deal(cursor.lastrowid)

    def get_deal(self, deal_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM deals WHERE id = ?", (deal_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_deals(self, client_id: Optional[int] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM deals WHERE 1=1"
            params = []
            if client_id:
                sql += " AND client_id = ?"
                params.append(client_id)
            if query:
                sql += " AND title LIKE ?"
                params.append(f"%{query}%")
            cursor.execute(sql, tuple(params))
            return [dict(row) for row in cursor.fetchall()]

    def update_deal(self, deal_id: int, update_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        deal = self.get_deal(deal_id)
        if not deal: return None

        fields = []
        params = []
        for k, v in update_data.items():
            if v is not None:
                fields.append(f"{k} = ?")
                params.append(v)
        
        if not fields: return deal

        sql = f"UPDATE deals SET {', '.join(fields)} WHERE id = ?"
        params.append(deal_id)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            conn.commit()
        return self.get_deal(deal_id)

    def delete_deal(self, deal_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
            conn.commit()
            return cursor.rowcount > 0

    # --- TASKS CRUD ---
    def create_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO tasks (client_id, deal_id, title, description, is_done) VALUES (?, ?, ?, ?, ?)",
                (task.get('client_id'), task.get('deal_id'), task['title'], task.get('description'), task.get('is_done', 0))
            )
            conn.commit()
            return self.get_task(cursor.lastrowid)

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_tasks(self, client_id: Optional[int] = None, deal_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM tasks WHERE 1=1"
            params = []
            if client_id:
                sql += " AND client_id = ?"
                params.append(client_id)
            if deal_id:
                sql += " AND deal_id = ?"
                params.append(deal_id)
            cursor.execute(sql, tuple(params))
            return [dict(row) for row in cursor.fetchall()]

    def update_task(self, task_id: int, update_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        task = self.get_task(task_id)
        if not task: return None

        fields = []
        params = []
        for k, v in update_data.items():
            if v is not None:
                fields.append(f"{k} = ?")
                params.append(v)
        
        if not fields: return task

        sql = f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?"
        params.append(task_id)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            conn.commit()
        return self.get_task(task_id)

    def delete_task(self, task_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            conn.commit()
            return cursor.rowcount > 0
