import aiosqlite
import hashlib
import secrets
from datetime import date, timedelta

DB = "habitflow.db"

def _hash_senha(senha: str) -> str:
    return hashlib.sha256(senha.encode()).hexdigest()

async def init_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                senha_hash TEXT NOT NULL,
                criado_em TEXT DEFAULT (date('now'))
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS sessoes (
                token TEXT PRIMARY KEY,
                usuario_id INTEGER NOT NULL,
                criado_em TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                cor TEXT DEFAULT '#a855f7',
                usuario_id INTEGER NOT NULL,
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS habitos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                descricao TEXT,
                categoria_id INTEGER,
                usuario_id INTEGER NOT NULL DEFAULT 1,
                criado_em TEXT DEFAULT (date('now')),
                FOREIGN KEY (categoria_id) REFERENCES categorias(id),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habito_id INTEGER NOT NULL,
                data TEXT DEFAULT (date('now')),
                FOREIGN KEY (habito_id) REFERENCES habitos(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS tarefas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                prioridade TEXT DEFAULT 'media',
                prazo TEXT,
                concluida INTEGER DEFAULT 0,
                usuario_id INTEGER NOT NULL DEFAULT 1,
                criado_em TEXT DEFAULT (date('now')),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS lembretes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                horario TEXT NOT NULL,
                ativo INTEGER DEFAULT 1,
                usuario_id INTEGER NOT NULL DEFAULT 1,
                criado_em TEXT DEFAULT (date('now')),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS perfil (
                id INTEGER PRIMARY KEY DEFAULT 1,
                nome TEXT DEFAULT 'Usuário',
                bio TEXT DEFAULT '',
                avatar TEXT DEFAULT '🧑'
            )
        ''')
        await db.execute('''
            INSERT OR IGNORE INTO perfil (id, nome, bio, avatar)
            VALUES (1, 'Usuário', '', '🧑')
        ''')
        await db.commit()

# ── Auth ────────────────────────────────────────────────

async def registrar_usuario(nome, email, senha):
    async with aiosqlite.connect(DB) as db:
        try:
            await db.execute(
                "INSERT INTO usuarios (nome, email, senha_hash) VALUES (?, ?, ?)",
                (nome, email, _hash_senha(senha))
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

async def login_usuario(email, senha):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id, nome FROM usuarios WHERE email = ? AND senha_hash = ?",
            (email, _hash_senha(senha))
        )
        row = await cur.fetchone()
        if not row:
            return None
        token = secrets.token_hex(32)
        await db.execute(
            "INSERT INTO sessoes (token, usuario_id) VALUES (?, ?)",
            (token, row[0])
        )
        await db.commit()
        return {"token": token, "id": row[0], "nome": row[1]}

async def get_usuario_por_token(token):
    if not token:
        return None
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT u.id, u.nome, u.email FROM usuarios u JOIN sessoes s ON u.id = s.usuario_id WHERE s.token = ?",
            (token,)
        )
        row = await cur.fetchone()
        if not row:
            return None
        return {"id": row[0], "nome": row[1], "email": row[2]}

async def logout_usuario(token):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM sessoes WHERE token = ?", (token,))
        await db.commit()

# ── Categorias ──────────────────────────────────────────

async def get_categorias(usuario_id):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT * FROM categorias WHERE usuario_id = ? ORDER BY nome",
            (usuario_id,)
        )
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_categoria(nome, cor, usuario_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO categorias (nome, cor, usuario_id) VALUES (?, ?, ?)",
            (nome, cor, usuario_id)
        )
        await db.commit()

async def deletar_categoria(categoria_id, usuario_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "DELETE FROM categorias WHERE id = ? AND usuario_id = ?",
            (categoria_id, usuario_id)
        )
        await db.commit()

# ── Hábitos ─────────────────────────────────────────────

def _calcular_streak(checkins_datas):
    if not checkins_datas:
        return 0
    datas = sorted(set(checkins_datas), reverse=True)
    hoje = date.today()
    streak = 0
    esperado = hoje
    for d in datas:
        data = date.fromisoformat(d)
        if data == esperado:
            streak += 1
            esperado -= timedelta(days=1)
        elif data == hoje - timedelta(days=1) and streak == 0:
            streak += 1
            esperado = data - timedelta(days=1)
        else:
            break
    return streak

async def get_habitos(usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("""
            SELECT h.*, c.nome as categoria_nome, c.cor as categoria_cor
            FROM habitos h
            LEFT JOIN categorias c ON h.categoria_id = c.id
            WHERE h.usuario_id = ?
            ORDER BY h.id DESC
        """, (usuario_id,))
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        habitos = [dict(zip(cols, r)) for r in rows]
        for h in habitos:
            cur2 = await db.execute(
                "SELECT data FROM checkins WHERE habito_id = ? ORDER BY data DESC",
                (h['id'],)
            )
            datas = [r[0] for r in await cur2.fetchall()]
            h['streak'] = _calcular_streak(datas)
            hoje = date.today().isoformat()
            cur3 = await db.execute(
                "SELECT id FROM checkins WHERE habito_id = ? AND data = ?",
                (h['id'], hoje)
            )
            h['feito_hoje'] = await cur3.fetchone() is not None
        return habitos

async def criar_habito(nome, descricao, categoria_id=None, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO habitos (nome, descricao, categoria_id, usuario_id) VALUES (?, ?, ?, ?)",
            (nome, descricao, categoria_id or None, usuario_id)
        )
        await db.commit()

async def deletar_habito(habito_id, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM checkins WHERE habito_id = ?", (habito_id,))
        await db.execute("DELETE FROM habitos WHERE id = ? AND usuario_id = ?", (habito_id, usuario_id))
        await db.commit()

async def fazer_checkin(habito_id):
    async with aiosqlite.connect(DB) as db:
        hoje = date.today().isoformat()
        cur = await db.execute(
            "SELECT id FROM checkins WHERE habito_id = ? AND data = ?",
            (habito_id, hoje)
        )
        if not await cur.fetchone():
            await db.execute(
                "INSERT INTO checkins (habito_id, data) VALUES (?, ?)",
                (habito_id, hoje)
            )
            await db.commit()

# ── Histórico ───────────────────────────────────────────

async def get_historico(usuario_id=1, limite=60):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("""
            SELECT c.data, h.nome as habito_nome, cat.nome as categoria_nome, cat.cor as categoria_cor
            FROM checkins c
            JOIN habitos h ON c.habito_id = h.id
            LEFT JOIN categorias cat ON h.categoria_id = cat.id
            WHERE h.usuario_id = ?
            ORDER BY c.data DESC, h.nome ASC
            LIMIT ?
        """, (usuario_id, limite))
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

# ── Tarefas ─────────────────────────────────────────────

async def get_tarefas(usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT * FROM tarefas WHERE usuario_id = ? ORDER BY concluida, id DESC",
            (usuario_id,)
        )
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_tarefa(titulo, prioridade, prazo, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO tarefas (titulo, prioridade, prazo, usuario_id) VALUES (?, ?, ?, ?)",
            (titulo, prioridade, prazo, usuario_id)
        )
        await db.commit()

async def concluir_tarefa(tarefa_id, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE tarefas SET concluida = 1 WHERE id = ? AND usuario_id = ?",
            (tarefa_id, usuario_id)
        )
        await db.commit()

async def deletar_tarefa(tarefa_id, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "DELETE FROM tarefas WHERE id = ? AND usuario_id = ?",
            (tarefa_id, usuario_id)
        )
        await db.commit()

# ── Lembretes ───────────────────────────────────────────

async def get_lembretes(usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT * FROM lembretes WHERE usuario_id = ? ORDER BY horario ASC",
            (usuario_id,)
        )
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_lembrete(titulo, horario, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO lembretes (titulo, horario, usuario_id) VALUES (?, ?, ?)",
            (titulo, horario, usuario_id)
        )
        await db.commit()

async def deletar_lembrete(lembrete_id, usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "DELETE FROM lembretes WHERE id = ? AND usuario_id = ?",
            (lembrete_id, usuario_id)
        )
        await db.commit()

# ── Perfil ──────────────────────────────────────────────

async def get_perfil():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT * FROM perfil WHERE id = 1")
        row = await cur.fetchone()
        cols = [c[0] for c in cur.description]
        return dict(zip(cols, row))

async def salvar_perfil(nome, bio, avatar):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "UPDATE perfil SET nome = ?, bio = ?, avatar = ? WHERE id = 1",
            (nome, bio, avatar)
        )
        await db.commit()

# ── Stats ───────────────────────────────────────────────

async def get_stats(usuario_id=1):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT COUNT(*) FROM habitos WHERE usuario_id = ?", (usuario_id,))
        total_habitos = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 1 AND usuario_id = ?", (usuario_id,))
        tarefas_concluidas = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 0 AND usuario_id = ?", (usuario_id,))
        tarefas_pendentes = (await cur.fetchone())[0]
        cur = await db.execute("""
            SELECT COUNT(*) FROM checkins c
            JOIN habitos h ON c.habito_id = h.id
            WHERE c.data = date('now') AND h.usuario_id = ?
        """, (usuario_id,))
        checkins_hoje = (await cur.fetchone())[0]
        cur = await db.execute("""
            SELECT c.data, COUNT(*) as total
            FROM checkins c JOIN habitos h ON c.habito_id = h.id
            WHERE c.data >= date('now', '-6 days') AND h.usuario_id = ?
            GROUP BY c.data ORDER BY c.data ASC
        """, (usuario_id,))
        rows = await cur.fetchall()
        checkins_semana = {r[0]: r[1] for r in rows}
        return {
            "total_habitos": total_habitos,
            "tarefas_concluidas": tarefas_concluidas,
            "tarefas_pendentes": tarefas_pendentes,
            "checkins_hoje": checkins_hoje,
            "checkins_semana": checkins_semana
        }