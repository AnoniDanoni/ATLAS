"""Integração local do ATLAS com o Cloven carregado no Revit."""

import json
import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from core import DIRETORIO_ATLAS


ESCOPO_ATUALIZACAO = {
    "Ambos": ("novos", "desatualizados"),
    "Novos": ("novos",),
    "Desatualizados": ("desatualizados",),
}
ACOES_CLOVEN = {
    "Formato configurado por pasta": (None, False),
    "NWC · Vista única": ("nwc", False),
    "NWC · Múltiplas vistas": ("nwc", True),
    "DWG · Vista única": ("dwg", False),
    "DWG · Múltiplas vistas": ("dwg", True),
    "IFC 2x3": ("ifc2x3", False),
    "IFC 4": ("ifc4", False),
    "Salvar RVT desanexado": ("rvt", False),
}


def detectar_versoes_revit():
    raizes = {os.environ.get("ProgramW6432"), os.environ.get("ProgramFiles")}
    versoes = {}
    for raiz in filter(None, raizes):
        for executavel in Path(raiz, "Autodesk").glob("Revit */Revit.exe"):
            if executavel.is_file():
                versoes[os.path.normcase(str(executavel))] = (executavel.parent.name, str(executavel))
    return sorted(versoes.values(), reverse=True)


def _processos_revit(executavel):
    comando = (
        '[Console]::OutputEncoding = [Text.Encoding]::UTF8\n'
        'Get-Process | Where-Object ProcessName -eq Revit | ForEach-Object {'
        ' "$($_.Id)|$($_.Path)|$($_.MainWindowHandle)" }'
    )
    processos = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", comando],
        capture_output=True, encoding="utf-8", timeout=10, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    caminho = os.path.normcase(os.path.realpath(executavel))
    return [
        (int(pid), int(janela))
        for pid, atual, janela in (linha.split("|", 2) for linha in processos.stdout.splitlines())
        if atual and os.path.normcase(os.path.realpath(atual)) == caminho
    ]


def abrir_revit(executavel):
    if not os.path.isfile(executavel) or os.path.basename(executavel).lower() != "revit.exe":
        raise FileNotFoundError(f"Revit.exe não encontrado em {executavel}")

    processos = _processos_revit(executavel)
    if processos:
        from ctypes import windll, wintypes

        janela = next((hwnd for _, hwnd in processos if hwnd), 0)
        if janela:
            hwnd = wintypes.HWND(janela)
            if windll.user32.IsIconic(hwnd):
                windll.user32.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
            windll.user32.SetForegroundWindow(hwnd)
        return [pid for pid, _ in processos], None

    processo = subprocess.Popen([executavel], cwd=os.path.dirname(executavel))
    return [processo.pid], processo


def montar_lote(resultados, escopo, acao, destino=None):
    formato, multiplas = ACOES_CLOVEN[acao]
    extensao = "ifc" if formato in ("ifc2x3", "ifc4") else formato
    lote = []
    for resultado in resultados.values():
        config = resultado["config"]
        saida = config["saida"].lower()
        if extensao not in (None, "rvt", saida):
            continue
        for categoria in ESCOPO_ATUALIZACAO[escopo]:
            for item in resultado[categoria]:
                arquivo = item["entrada"]["caminho"]
                nome = Path(item.get("saida", item["entrada"])["caminho"]).stem
                lote.append({
                    "file": os.path.abspath(arquivo),
                    "folder": os.path.abspath(destino or config.get("pasta_saida") or config["caminho"]),
                    "format": formato or saida,
                    "multiple": multiplas,
                    "name": nome,
                })
    return lote


def _trocar_mensagem(pid, pedido):
    import _winapi as win
    from ctypes import WinDLL, WinError, byref, get_last_error, wintypes

    def aguardar(operacao):
        if win.WaitForSingleObject(operacao.event, 5000) != win.WAIT_OBJECT_0:
            operacao.cancel()
            raise TimeoutError("O Cloven demorou para responder.")
        tamanho, erro = operacao.GetOverlappedResult(True)
        if erro:
            raise OSError(f"Erro ao comunicar com o Cloven ({erro}).")
        return tamanho

    mensagem = (json.dumps(pedido, ensure_ascii=False) + "\n").encode("utf-8")
    seguranca = 0x100000 | 0x10000  # SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION
    canal = win.CreateFile(
        rf"\\.\pipe\ClovenAtlas-{pid}", win.GENERIC_READ | win.GENERIC_WRITE,
        0, 0, win.OPEN_EXISTING, win.FILE_FLAG_OVERLAPPED | seguranca, 0,
    )
    try:
        servidor = wintypes.ULONG()
        kernel32 = WinDLL("kernel32", use_last_error=True)
        if not kernel32.GetNamedPipeServerProcessId(wintypes.HANDLE(canal), byref(servidor)):
            raise WinError(get_last_error())
        if servidor.value != pid:
            raise OSError("O canal não pertence à instância selecionada do Revit.")
        escrita, _ = win.WriteFile(canal, mensagem, overlapped=True)
        if aguardar(escrita) != len(mensagem):
            raise OSError("Envio incompleto para o Cloven.")

        resposta = bytearray()
        while not resposta.endswith(b"\n"):
            leitura, _ = win.ReadFile(canal, 65536, overlapped=True)
            if not aguardar(leitura):
                raise OSError("O Cloven encerrou a conexão sem responder.")
            resposta.extend(leitura.getbuffer())
    finally:
        win.CloseHandle(canal)

    dados = json.loads(resposta)
    if dados["result"] != "ok":
        raise RuntimeError(dados["message"])
    return dados


def _enviar(pid, pedido, tentativas=5):
    for tentativa in range(tentativas):
        try:
            return _trocar_mensagem(pid, pedido)
        except OSError:
            if tentativa == tentativas - 1:
                raise
            time.sleep(0.5)


def _conectar(executavel, progresso):
    processos, processo_novo = abrir_revit(executavel)
    limite = time.monotonic() + (180 if processo_novo else 20)
    progresso("Aguardando o Cloven carregar no Revit…")
    while time.monotonic() < limite:
        if processo_novo and processo_novo.poll() is not None:
            raise RuntimeError("O Revit foi fechado antes de carregar o Cloven.")
        incompativel = ocupado = False
        for pid in processos:
            try:
                resposta = _trocar_mensagem(pid, {"command": "PING"})
            except OSError:
                continue
            if resposta["protocol"] != 2:
                incompativel = True
                continue
            if resposta["state"] not in ("pending", "running"):
                return pid
            ocupado = True
        if ocupado:
            progresso("Aguardando o Cloven terminar o lote em andamento…")
        elif incompativel:
            raise RuntimeError("Atualize o ClovenRevit no AppData e reinicie esta versão do Revit.")
        time.sleep(1)
    raise RuntimeError("ClovenRevit indisponível. Confira a aba Cloven e a instalação no AppData desta versão.")


def atualizar_no_revit(executavel, lote, progresso):
    if not 1 <= len(lote) <= 5000:
        raise ValueError("Selecione de 1 a 5.000 modelos por atualização.")

    pid = _conectar(executavel, progresso)
    identificador = uuid4().hex
    progresso("Enviando arquivos ao Cloven…")
    _enviar(pid, {"command": "RUN", "id": identificador, "jobs": lote})
    respostas = []
    erro = None
    try:
        while True:
            status = _enviar(pid, {"command": "STATUS", "id": identificador, "offset": len(respostas)})
            respostas.extend(status["results"])
            if status["state"] == "done":
                if len(respostas) == len(lote):
                    break
                if not status["results"]:
                    raise RuntimeError("O Cloven encerrou o lote com resultados incompletos.")
                continue
            if status["state"] == "pending":
                progresso("Aguardando o Revit ficar disponível para executar o lote…")
            else:
                progresso(f"Processando no Revit · {len(respostas)}/{len(lote)}")
            time.sleep(1)
    except (OSError, RuntimeError) as falha:
        erro = f"O acompanhamento do lote foi interrompido. {falha}"

    linhas = [f"Revit: {executavel}", f"Lote: {identificador}"]
    for job, resultado in zip(lote, respostas):
        status = "OK" if resultado["success"] else "ERRO"
        linhas.append(f"[{status}] {job['file']} → {job['folder']} ({job['format']})\n{resultado['message']}")
    if erro:
        linhas.append(erro)
    log = Path(DIRETORIO_ATLAS, "logs", f"revit-{identificador}.txt")
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("\n\n".join(linhas) + "\n", encoding="utf-8")
    except OSError:
        log = None
    return respostas, erro, log
