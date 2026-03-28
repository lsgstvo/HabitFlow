import aiosqlite
from datetime import date, timedelta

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
        await db.execute('''
            CREATE TABLE IF NOT EXISTS lembretes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                horario TEXT NOT NULL,
                ativo INTEGER DEFAULT 1,
                criado_em TEXT DEFAULT (date('now'))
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

async def get_habitos():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT * FROM habitos ORDER BY id DESC")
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

async def criar_habito(nome, descricao):
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT INTO habitos (nome, descricao) VALUES (?, ?)", (nome, descricao))
        await db.commit()

async def deletar_habito(habito_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM checkins WHERE habito_id = ?", (habito_id,))
        await db.execute("DELETE FROM habitos WHERE id = ?", (habito_id,))
        await db.commit()

async def fazer_checkin(habito_id):
    async with aiosqlite.connect(DB) as db:
        hoje = date.today().isoformat()
        cur = await db.execute(
            "SELECT id FROM checkins WHERE habito_id = ? AND data = ?",
            (habito_id, hoje)
        )
        if not await cur.fetchone():
            await db.execute("INSERT INTO checkins (habito_id, data) VALUES (?, ?)", (habito_id, hoje))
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

async def deletar_tarefa(tarefa_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM tarefas WHERE id = ?", (tarefa_id,))
        await db.commit()

async def get_lembretes():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT * FROM lembretes ORDER BY horario ASC")
        rows = await cur.fetchall()
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in rows]

async def criar_lembrete(titulo, horario):
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT INTO lembretes (titulo, horario) VALUES (?, ?)", (titulo, horario))
        await db.commit()

async def deletar_lembrete(lembrete_id):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM lembretes WHERE id = ?", (lembrete_id,))
        await db.commit()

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

async def get_stats():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT COUNT(*) FROM habitos")
        total_habitos = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 1")
        tarefas_concluidas = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 0")
        tarefas_pendentes = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM checkins WHERE data = date('now')")
        checkins_hoje = (await cur.fetchone())[0]
        cur = await db.execute("""
            SELECT data, COUNT(*) as total
            FROM checkins
            WHERE data >= date('now', '-6 days')
            GROUP BY data ORDER BY data ASC
        """)
        rows = await cur.fetchall()
        checkins_semana = {r[0]: r[1] for r in rows}
        return {
            "total_habitos": total_habitos,
            "tarefas_concluidas": tarefas_concluidas,
            "tarefas_pendentes": tarefas_pendentes,
            "checkins_hoje": checkins_hoje,
            "checkins_semana": checkins_semana
        }