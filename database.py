import aiosqlite

DB = "habitflow.db"

async def init_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS habitos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                descricao TEXT,
                criado_em TEXT DEFAULT (date('now'))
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
                criado_em TEXT DEFAULT (date('now'))
            )
        ''')
        await db.commit()

async def get_habitos():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT * FROM habitos ORDER BY id DESC")
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_habito(nome, descricao):
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT INTO habitos (nome, descricao) VALUES (?, ?)", (nome, descricao))
        await db.commit()

async def fazer_checkin(habito_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT INTO checkins (habito_id) VALUES (?)", (habito_id,))
        await db.commit()

async def get_tarefas():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT * FROM tarefas ORDER BY concluida, id DESC")
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_tarefa(titulo, prioridade, prazo):
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT INTO tarefas (titulo, prioridade, prazo) VALUES (?, ?, ?)", (titulo, prioridade, prazo))
        await db.commit()

async def concluir_tarefa(tarefa_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute("UPDATE tarefas SET concluida = 1 WHERE id = ?", (tarefa_id,))
        await db.commit()