"""Abertura de modelos pela API Automation do Navisworks Manage 2024."""

import atexit
import os
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from core import DIRETORIO_ATLAS


def _executar(comando, pasta, mensagem):
    processo = subprocess.run(
        comando, cwd=pasta, stdin=subprocess.DEVNULL, capture_output=True,
        encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if processo.returncode != 0:
        detalhe = processo.stderr.strip() or processo.stdout.strip() or f'Código de saída {processo.returncode}.'
        raise RuntimeError(f'{mensagem}\n{detalhe}')


def _obter_plugin_selection_tree(comando_compilacao, fonte, api):
    chave = sha256(fonte.read_bytes() + api.read_bytes()).hexdigest()
    cache = Path(DIRETORIO_ATLAS, 'navisworks', chave)
    plugin = cache / 'NavisworksSelectionTree.dll'
    if not plugin.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        # O Navisworks mantém a DLL carregada enquanto o modelo está aberto.
        with TemporaryDirectory(dir=cache) as pasta:
            compilado = Path(pasta, plugin.name)
            _executar(
                [*comando_compilacao, '/target:library', f'/reference:{api}', f'/out:{compilado}', str(fonte)],
                pasta, 'Não foi possível compilar a leitura da Selection Tree.',
            )
            try:
                compilado.rename(plugin)
            except FileExistsError:
                pass  # Outra instância do ATLAS publicou o mesmo plug-in.
    return plugin


def _iniciar_ponte(pasta, lista_nwc):
    raizes = (os.getenv('ProgramW6432'), os.getenv('ProgramFiles'))
    for raiz in filter(None, raizes):
        dll = Path(raiz, 'Autodesk', 'Navisworks Manage 2024', 'Autodesk.Navisworks.Automation.dll')
        if dll.is_file():
            break
    else:
        raise FileNotFoundError('A API Automation do Navisworks Manage 2024 não foi encontrada.')

    fonte = Path(__file__).with_name('NavisworksBridge.cs')
    fonte_plugin = fonte.with_name('NavisworksSelectionTree.cs')
    api = dll.with_name('Autodesk.Navisworks.Api.dll')
    compilador = Path(os.environ['SystemRoot'], 'Microsoft.NET', 'Framework64', 'v4.0.30319', 'csc.exe')
    comando_compilacao = [str(compilador), '/nologo', '/utf8output', '/platform:x64']
    plugin = _obter_plugin_selection_tree(comando_compilacao, fonte_plugin, api)
    ponte = Path(pasta, 'NavisworksBridge.exe')
    _executar(
        [*comando_compilacao, f'/reference:{dll}', f'/out:{ponte}', str(fonte)],
        pasta, 'Não foi possível compilar a integração C# com o Navisworks.',
    )
    return subprocess.Popen(
        [str(ponte), str(dll), str(plugin), str(lista_nwc)], cwd=dll.parent,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW,
    )


class SessaoNavisworks:
    """Usa a mesma instância do Navisworks enquanto o ATLAS percorre as áreas."""

    def __init__(self):
        self._temporarios = None
        self._processo = None
        self._fechamento = Lock()

    def abrir_nwf(self, caminho, pastas_area):
        modelo = Path(caminho).absolute()
        if modelo.suffix.lower() != '.nwf':
            raise ValueError('O arquivo mapeado precisa ter extensão .nwf.')
        if not modelo.is_file():
            raise FileNotFoundError(f'Arquivo NWF não encontrado:\n{modelo}')

        if self._temporarios is None:
            self._temporarios = TemporaryDirectory(prefix='atlas-navis-')
            atexit.register(self.fechar)
        pasta = self._temporarios.name
        lista_nwc = Path(pasta, 'nwcs.txt')
        if self._processo is None:
            self._processo = _iniciar_ponte(pasta, lista_nwc)

        lista_nwc.unlink(missing_ok=True)
        self._enviar_comando('OPEN', modelo)
        return _comparar_nwcs(pastas_area, lista_nwc.read_text(encoding='utf-8').splitlines())

    def salvar_nwf(self, caminho_modelo):
        modelo = Path(caminho_modelo).absolute()
        if modelo.suffix.lower() != '.nwf':
            raise ValueError('O modelo a salvar precisa ter extensão .nwf.')

        self._enviar_comando('SAVE_NWF', modelo)
        if not modelo.is_file():
            raise RuntimeError(f'O NWF salvo não foi encontrado:\n{modelo}')
        return str(modelo)

    def publicar_nwd(self, caminho_modelo, destino):
        modelo = Path(caminho_modelo).absolute()
        destino = Path(destino).absolute()
        if destino.suffix.lower() != '.nwd':
            raise ValueError('Escolha um arquivo com extensão .nwd.')

        with TemporaryDirectory(prefix='.atlas-nwd-', dir=destino.parent) as pasta:
            temporario = Path(pasta, destino.name)
            self._enviar_comando('PUBLISH', modelo, temporario)
            temporario.replace(destino)

    def _enviar_comando(self, comando, *caminhos):
        if self._processo is None:
            raise RuntimeError('Abra o NWF da área antes de salvar ou publicar.')
        mensagem = '\t'.join([comando, *map(str, caminhos)]) + '\n'
        try:
            self._processo.stdin.write(mensagem)
            self._processo.stdin.flush()
        except OSError as erro:
            raise RuntimeError('A conexão com a janela aberta do Navisworks foi encerrada.') from erro

        resposta = self._processo.stdout.readline().rstrip('\r\n')
        if resposta.startswith('ERRO '):
            raise RuntimeError(resposta.removeprefix('ERRO '))
        if resposta != 'OK':
            raise RuntimeError('O Navisworks encerrou a conexão antes de concluir a leitura do modelo.')

    def fechar(self):
        with self._fechamento:
            try:
                if self._processo is not None:
                    with self._processo as processo:
                        try:
                            processo.stdin.close()
                        except BrokenPipeError:
                            pass
                        try:
                            processo.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            processo.kill()
                    self._processo = None
            finally:
                if self._temporarios is not None:
                    self._temporarios.cleanup()
                    self._temporarios = None
                atexit.unregister(self.fechar)


def _comparar_nwcs(pastas_area, nomes_na_arvore):
    presentes = {nome.casefold() for nome in nomes_na_arvore}
    faltantes = {}
    for pasta in pastas_area:
        try:
            with os.scandir(pasta) as arquivos:
                for arquivo in arquivos:
                    nome = arquivo.name.casefold()
                    if nome.endswith('.nwc') and nome not in presentes and arquivo.is_file():
                        faltantes.setdefault(nome, arquivo.name)
        except OSError as erro:
            raise OSError(f'Não foi possível consultar a pasta mapeada:\n{pasta}\n{erro.strerror}') from erro
    return sorted(faltantes.values(), key=str.casefold)
