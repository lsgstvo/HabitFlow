from fastapi import FastAPI, Request, Form, Cookie, Response
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
import database as db
import csv
import io

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

def get_uid(usuario):
    return usuario['id'] if usuario else 1

# ── Auth ────────────────────────────────────────────────

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html", context={})

@app.post("/login")
async def login(response: Response, email: str = Form(...), senha: str = Form(...)):
    usuario = await db.login_usuario(email, senha)
    if not usuario:
        return RedirectResponse("/login?erro=1", status_code=303)
    resp = RedirectResponse("/", status_code=303)
    resp.set_cookie("session_token", usuario['token'], httponly=True, max_age=60*60*24*30)
    return resp

@app.get("/registro", response_class=HTMLResponse)
async def registro_page(request: Request):
    return templates.TemplateResponse(request=request, name="registro.html", context={})

@app.post("/registro")
async def registro(nome: str = Form(...), email: str = Form(...), senha: str = Form(...)):
    ok = await db.registrar_usuario(nome, email, senha)
    if not ok:
        return RedirectResponse("/registro?erro=1", status_code=303)
    return RedirectResponse("/login?ok=1", status_code=303)

@app.post("/logout")
async def logout(session_token: str = Cookie(default=None)):
    if session_token:
        await db.logout_usuario(session_token)
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("session_token")
    return resp

# ── Páginas principais ──────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    uid = get_uid(usuario)
    habitos = await db.get_habitos(uid)
    tarefas = await db.get_tarefas(uid)
    lembretes = await db.get_lembretes(uid)
    categorias = await db.get_categorias(uid)
    return templates.TemplateResponse(request=request, name="index.html", context={
        "usuario": usuario,
        "habitos": habitos,
        "tarefas": tarefas,
        "lembretes": lembretes,
        "categorias": categorias
    })

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    uid = get_uid(usuario)
    stats = await db.get_stats(uid)
    habitos = await db.get_habitos(uid)
    historico = await db.get_historico(uid)
    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "usuario": usuario,
        "stats": stats,
        "habitos": habitos,
        "historico": historico
    })

@app.get("/perfil", response_class=HTMLResponse)
async def perfil(request: Request, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    uid = get_uid(usuario)
    perfil = await db.get_perfil()
    habitos = await db.get_habitos(uid)
    tarefas = await db.get_tarefas(uid)
    return templates.TemplateResponse(request=request, name="perfil.html", context={
        "usuario": usuario,
        "perfil": perfil,
        "habitos": habitos,
        "tarefas": tarefas
    })

@app.post("/perfil/salvar")
async def salvar_perfil(nome: str = Form(...), bio: str = Form(""), avatar: str = Form("🧑")):
    await db.salvar_perfil(nome, bio, avatar)
    return RedirectResponse("/perfil", status_code=303)

# ── Categorias ──────────────────────────────────────────

@app.post("/categorias/criar")
async def criar_categoria(
    nome: str = Form(...),
    cor: str = Form("#a855f7"),
    session_token: str = Cookie(default=None)
):
    usuario = await db.get_usuario_por_token(session_token)
    await db.criar_categoria(nome, cor, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

@app.post("/categorias/{categoria_id}/deletar")
async def deletar_categoria(categoria_id: int, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    await db.deletar_categoria(categoria_id, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

# ── Hábitos ─────────────────────────────────────────────

@app.post("/habitos/criar")
async def criar_habito(
    nome: str = Form(...),
    descricao: str = Form(""),
    categoria_id: str = Form(""),
    session_token: str = Cookie(default=None)
):
    usuario = await db.get_usuario_por_token(session_token)
    await db.criar_habito(nome, descricao, categoria_id or None, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

@app.post("/habitos/{habito_id}/checkin")
async def checkin(habito_id: int):
    await db.fazer_checkin(habito_id)
    return RedirectResponse("/", status_code=303)

@app.post("/habitos/{habito_id}/deletar")
async def deletar_habito(habito_id: int, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    await db.deletar_habito(habito_id, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

# ── Tarefas ─────────────────────────────────────────────

@app.post("/tarefas/criar")
async def criar_tarefa(
    titulo: str = Form(...),
    prioridade: str = Form("media"),
    prazo: str = Form(""),
    session_token: str = Cookie(default=None)
):
    usuario = await db.get_usuario_por_token(session_token)
    await db.criar_tarefa(titulo, prioridade, prazo or None, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

@app.post("/tarefas/{tarefa_id}/concluir")
async def concluir(tarefa_id: int, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    await db.concluir_tarefa(tarefa_id, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

@app.post("/tarefas/{tarefa_id}/deletar")
async def deletar_tarefa(tarefa_id: int, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    await db.deletar_tarefa(tarefa_id, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

# ── Lembretes ───────────────────────────────────────────

@app.post("/lembretes/criar")
async def criar_lembrete(
    titulo: str = Form(...),
    horario: str = Form(...),
    session_token: str = Cookie(default=None)
):
    usuario = await db.get_usuario_por_token(session_token)
    await db.criar_lembrete(titulo, horario, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

@app.post("/lembretes/{lembrete_id}/deletar")
async def deletar_lembrete(lembrete_id: int, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    await db.deletar_lembrete(lembrete_id, get_uid(usuario))
    return RedirectResponse("/", status_code=303)

# ── Exportar CSV ────────────────────────────────────────

@app.get("/exportar/habitos")
async def exportar_habitos(session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    habitos = await db.get_habitos(get_uid(usuario))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Nome", "Descrição", "Categoria", "Streak", "Feito hoje", "Criado em"])
    for h in habitos:
        writer.writerow([
            h['nome'], h['descricao'] or '',
            h['categoria_nome'] or 'Sem categoria',
            h['streak'], 'Sim' if h['feito_hoje'] else 'Não',
            h['criado_em']
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=habitos.csv"}
    )

@app.get("/exportar/tarefas")
async def exportar_tarefas(session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    tarefas = await db.get_tarefas(get_uid(usuario))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Título", "Prioridade", "Prazo", "Concluída", "Criado em"])
    for t in tarefas:
        writer.writerow([
            t['titulo'], t['prioridade'],
            t['prazo'] or '', 'Sim' if t['concluida'] else 'Não',
            t['criado_em']
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=tarefas.csv"}
    )

@app.get("/exportar/historico")
async def exportar_historico(session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    historico = await db.get_historico(get_uid(usuario), limite=1000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Data", "Hábito", "Categoria"])
    for h in historico:
        writer.writerow([h['data'], h['habito_nome'], h['categoria_nome'] or 'Sem categoria'])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=historico.csv"}
    )

# ── Pomodoro ────────────────────────────────────────────

@app.get("/pomodoro", response_class=HTMLResponse)
async def pomodoro(request: Request, session_token: str = Cookie(default=None)):
    usuario = await db.get_usuario_por_token(session_token)
    return templates.TemplateResponse(request=request, name="pomodoro.html", context={
        "usuario": usuario
    })