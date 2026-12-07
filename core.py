# -*- coding: utf-8 -*-
# core.py - Lógica principal do ATLAS

import os
import json
import re
from datetime import datetime


# ==================== CONFIGURAÇÃO DE DIRETÓRIO ====================

def obter_diretorio_atlas():
    """
    Retorna o caminho do diretório Atlas em AppData/Local. 
    Cria o diretório se não existir. 
    """
    appdata_local = os.getenv('LOCALAPPDATA')
    
    if appdata_local:
        diretorio_atlas = os.path.join(appdata_local, 'Atlas')
    else:
        diretorio_atlas = r'C:\Atlas'
    
    try:
        os.makedirs(diretorio_atlas, exist_ok=True)
        print(f"[INFO] Diretório Atlas: {diretorio_atlas}")
    except Exception as e:
        print(f"[ERRO] Não foi possível criar diretório Atlas: {e}")
        diretorio_atlas = os.getcwd()
    
    return diretorio_atlas


DIRETORIO_ATLAS = obter_diretorio_atlas()
CONFIG_FILE = os.path.join(DIRETORIO_ATLAS, "config_pastas.json")


# ==================== FUNÇÕES DE CONFIGURAÇÃO ====================

def carregar_config():
    """Carrega todas as sessões do arquivo de config"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                print(f"[INFO] Configuração carregada de: {CONFIG_FILE}")
                
                if 'arquivos_ignorados' not in config:
                    config['arquivos_ignorados'] = {}
                    print(f"[INFO] Estrutura 'arquivos_ignorados' adicionada")
                
                if 'relatorios_inaptid' not in config:
                    config['relatorios_inaptid'] = {}
                    print(f"[INFO] Estrutura 'relatorios_inaptid' adicionada")
                
                if 'status_arquivos' not in config:
                    config['status_arquivos'] = {}
                    print(f"[INFO] Estrutura 'status_arquivos' adicionada")
                
                return config
        except Exception as e:
            print(f"[ERRO] Erro ao carregar config: {e}")
    
    print(f"[INFO] Criando nova configuração padrão")
    return {
        'sessao_ativa': 'Padrão',
        'sessoes': {
            'Padrão': {
                'data_criacao': datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                'pastas': []
            }
        },
        'ultimas_extensoes': {
            'entrada': 'rvt',
            'saida': 'ifc'
        },
        'arquivos_ignorados': {},
        'relatorios_inaptid': {},
        'status_arquivos': {}
    }


def salvar_config(config_completo):
    """Salva toda a configuração incluindo todas as sessões"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config_completo, f, indent=2, ensure_ascii=False)
        print(f"[INFO] Configuração salva em: {CONFIG_FILE}")
    except Exception as e:
        print(f"[ERRO] Erro ao salvar config: {e}")
        from tkinter import messagebox
        messagebox.showerror("Erro", f"Não foi possível salvar configuração:\n{e}")


def obter_pastas_sessao(config, nome_sessao):
    """Retorna a lista de pastas de uma sessão específica, ordenadas alfabeticamente"""
    pastas = config['sessoes'].get(nome_sessao, {}).get('pastas', [])
    # Ordenar alfabeticamente por caminho (case-insensitive)
    return sorted(pastas, key=lambda p: p['caminho'].lower())


def atualizar_pastas_sessao(config, nome_sessao, pastas):
    """Atualiza as pastas de uma sessão específica"""
    if nome_sessao in config['sessoes']:
        config['sessoes'][nome_sessao]['pastas'] = pastas
        config['sessoes'][nome_sessao]['ultima_modificacao'] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")


# ==================== FUNÇÕES DO MONITOR ====================

def extrair_nome_base(nome_arquivo, extensao_alvo):
    """Extrai o nome base de um arquivo, removendo todas as extensões"""
    nome = nome_arquivo
    if nome.lower().endswith(f'.{extensao_alvo.lower()}'):
        nome = nome[:-len(extensao_alvo) - 1]
    while True:
        base, ext = os.path.splitext(nome)
        if ext:
            nome = base
        else:
            break
    return nome


def escanear_pasta(caminho, extensao, ignorar_backups=False):
    """
    Escaneia uma pasta procurando por arquivos com extensão específica.
    Retorna dicionário com metadados dos arquivos encontrados.
    """
    arquivos = {}
    try:
        nomes = os.listdir(caminho)
        nomes_pasta = {nome.casefold() for nome in nomes}
        for nome in nomes:
            caminho_completo = os.path.join(caminho, nome)
            if os.path.isfile(caminho_completo) and nome.lower().endswith(f'.{extensao.lower()}'):
                nome_base = os.path.splitext(nome)[0].casefold()
                if ignorar_backups and extensao.lower() in ('rvt', 'rfa'):
                    backup = re.fullmatch(r'(.+)\.\d{4}', nome_base)
                    if backup and f'{backup[1]}.{extensao.lower()}' in nomes_pasta:
                        continue
                try:
                    timestamp = os.path.getmtime(caminho_completo)
                    arquivos[nome_base] = {
                        'nome': nome,
                        'caminho': caminho_completo,
                        'data': datetime.fromtimestamp(timestamp).strftime("%d/%m/%Y %H:%M"),
                        'timestamp': timestamp
                    }
                except:
                    pass
    except PermissionError:
        pass
    except FileNotFoundError:
        pass
    
    return arquivos


def verificar_atualizacoes(pastas_config):
    """
    Verifica atualizações de arquivos nas pastas configuradas.
    Compara timestamps de entrada e saída.
    Se 'pasta_saida' estiver definida na configuração, busca os arquivos de saída lá.
    """
    resultados_por_pasta = {}
    for config in pastas_config:
        caminho = config['caminho']
        entrada_ext = config['entrada']
        saida_ext = config['saida']
        
        # Se pasta_saida estiver definida, usar para buscar arquivos de saída
        caminho_saida = config.get('pasta_saida') or caminho

        arquivos_entrada = escanear_pasta(caminho, entrada_ext, ignorar_backups=True)
        arquivos_saida = escanear_pasta(caminho_saida, saida_ext)

        desatualizados = []
        novos = []
        atualizados = []

        for chave, info_entrada in arquivos_entrada.items():
            nome_base = extrair_nome_base(info_entrada['nome'], entrada_ext)
            # Reconhece também a nomenclatura gerada pelos exportadores do Cloven.
            cloven = re.sub(r'_desanexado(?: - navisworks)?$', '', chave).strip()
            info_saida = arquivos_saida.get(chave)
            for alias in (f'{chave}.{entrada_ext.lower()}', cloven):
                if info_saida is None and alias not in arquivos_entrada:
                    info_saida = arquivos_saida.get(alias)
            if info_saida is not None:
                diff_seg = info_entrada['timestamp'] - info_saida['timestamp']
                diff_dias = diff_seg / 86400
                if diff_seg > 3600:
                    desatualizados.append({
                        'nome_base': nome_base,
                        'entrada': info_entrada,
                        'saida': info_saida,
                        'dias': round(diff_dias, 1),
                        'filtro_entrada': entrada_ext,
                        'filtro_saida': saida_ext
                    })
                else:
                    atualizados.append({
                        'nome_base': nome_base,
                        'entrada': info_entrada,
                        'saida': info_saida
                    })
            else:
                novos.append({
                    'nome_base': nome_base,
                    'entrada': info_entrada,
                    'filtro_entrada': entrada_ext,
                    'filtro_saida': saida_ext
                })

        resultados_por_pasta[caminho] = {
            'config': config,
            'novos': novos,
            'desatualizados': desatualizados,
            'atualizados': atualizados,
            'total_entrada': len(arquivos_entrada),
            'total_saida': len(arquivos_saida)
        }
    return resultados_por_pasta
