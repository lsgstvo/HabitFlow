from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
import database as db

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    habitos = await db.get_habitos()
    tarefas = await db.get_tarefas()
    return templates.TemplateResponse(
        request=request, name="index.html", context={
            "habitos": habitos,
            "tarefas": tarefas
        }
    )

@app.post("/habitos/criar")
async def criar_habito(nome: str = Form(...), descricao: str = Form("")):
    await db.criar_habito(nome, descricao)
    return RedirectResponse("/", status_code=303)

@app.post("/habitos/{habito_id}/checkin")
async def checkin(habito_id: int):
    await db.fazer_checkin(habito_id)
    return RedirectResponse("/", status_code=303)

@app.post("/tarefas/criar")
async def criar_tarefa(titulo: str = Form(...), prioridade: str = Form("media"), prazo: str = Form("")):
    await db.criar_tarefa(titulo, prioridade, prazo or None)
    return RedirectResponse("/", status_code=303)

@app.post("/tarefas/{tarefa_id}/concluir")
async def concluir(tarefa_id: int):
    await db.concluir_tarefa(tarefa_id)
    return RedirectResponse("/", status_code=303)
