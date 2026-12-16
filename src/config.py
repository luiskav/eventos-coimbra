"""Configuração da app (Fase 3, tarefa 3.1; versão final na Fase 5, tarefa 5.1).

Tudo o que muda de cidade para cidade vem de src/conf/config.json.
As ligações ao Supabase vêm de src/conf/secrets.json (gerado no CI)
ou das variáveis de ambiente SUPABASE_URL e SUPABASE_ANON_KEY (em desenvolvimento).
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import i18n

PASTA_CONF = Path(__file__).parent / "conf"

PADRAO: dict = {
    "nome": "Eventos",
    "cidade": "",
    "slogan": "",
    "dias_agenda": 30,
    "categorias": {"outro": "Outros"},
    # FASE 5: aparência e textos
    "cor_primaria": "#8E1B3A",
    "cores_categorias": {},
    "logotipo": "",
    "contacto": "",
    "marca": "",  # nome comercial (ex.: Cidral Solutions); vazio = não aparece
    "responsavel": "",  # nome legal da empresa (aparece no Sobre e nas páginas legais)
    "texto_sobre": "",
    # FASE G: tema escuro e letras (ver docs/DESIGN.md)
    "cor_fundo": "#0A0A0A",
    "cor_superficie": "#161618",
    "cor_superficie_2": "#1F1F22",
    "cor_texto": "#F5F5F7",
    "cor_texto_2": "#8E8E93",
    "cor_destaque": "#C9A55C",
    "fonte_texto": "Inter",
    "fonte_destaque": "InterSemi",
    "fonte_titulos": "InterDisplay",
    # Versão beta: página Sobre, partilha da app e páginas legais
    "versao": "",
    "url_site": "",
    "frases_sobre": [],
    # Ideia 1 do Palcus: link do Google Form "Sugerir um evento" (vazio = email)
    "url_sugerir": "",
    # Versão em inglês da interface (os eventos ficam na língua original)
    "categorias_en": {},
    "slogan_en": "",
    "texto_sobre_en": "",
    "frases_sobre_en": [],
    # Configuração remota (ver remoto.py): o que muda sem nova versão da app
    "periodo_inicial": "hoje",  # hoje, fim_de_semana ou tudo
    "por_pagina": 60,  # eventos antes do "Ver mais"
    "aviso": {},  # faixa no topo: {"texto", "texto_en", "link", "desde", "ate"}
    "versao_minima": "",  # abaixo desta, a app Android sugere atualizar
    "url_loja": "",  # link da app na Play Store
    "funcionalidades": {},  # interruptores: {"gratis": true, "sugerir": true, "partilha": true}
}


@dataclass(frozen=True)
class Config:
    nome: str
    cidade: str
    slogan: str
    dias_agenda: int
    categorias: dict[str, str]
    cor_primaria: str = "#8E1B3A"
    cores_categorias: dict[str, str] = field(default_factory=dict)
    logotipo: str = ""
    contacto: str = ""
    marca: str = ""
    responsavel: str = ""
    texto_sobre: str = ""
    cor_fundo: str = "#0A0A0A"
    cor_superficie: str = "#161618"
    cor_superficie_2: str = "#1F1F22"
    cor_texto: str = "#F5F5F7"
    cor_texto_2: str = "#8E8E93"
    cor_destaque: str = "#C9A55C"
    fonte_texto: str = "Inter"
    fonte_destaque: str = "InterSemi"
    fonte_titulos: str = "InterDisplay"
    versao: str = ""
    url_site: str = ""  # endereço público do site; as páginas legais ficam aqui
    frases_sobre: list[str] = field(default_factory=list)
    url_sugerir: str = ""
    categorias_en: dict[str, str] = field(default_factory=dict)
    slogan_en: str = ""
    texto_sobre_en: str = ""
    frases_sobre_en: list[str] = field(default_factory=list)
    periodo_inicial: str = "hoje"
    por_pagina: int = 60
    aviso: dict = field(default_factory=dict)
    versao_minima: str = ""
    url_loja: str = ""
    funcionalidades: dict[str, bool] = field(default_factory=dict)
    supabase_url: str = ""
    supabase_anon_key: str = ""

    @property
    def tem_supabase(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    def url_pagina(self, nome: str) -> str:
        """Ex.: url_pagina('privacidade') -> https://.../privacidade.html"""
        return f"{self.url_site.rstrip('/')}/{nome}.html" if self.url_site else ""

    def ativo(self, funcionalidade: str) -> bool:
        """Interruptores da configuração remota (por omissão, tudo ligado)."""
        return self.funcionalidades.get(funcionalidade, True) is not False

    def rotulo_categoria(self, codigo: str) -> str:
        return self.categorias_idioma().get(codigo, codigo.capitalize())

    def categorias_idioma(self) -> dict[str, str]:
        """As categorias (mesma ordem) com o rótulo na língua atual."""
        if i18n.idioma() == "en" and self.categorias_en:
            return {c: self.categorias_en.get(c, r) for c, r in self.categorias.items()}
        return self.categorias

    def texto(self, campo: str):
        """slogan, texto_sobre ou frases_sobre na língua atual (com recurso ao português)."""
        if i18n.idioma() == "en":
            valor = getattr(self, f"{campo}_en", None)
            if valor:
                return valor
        return getattr(self, campo)

    def url_pagina_idioma(self, nome: str) -> str:
        """Páginas legais: privacidade/termos em português, privacy/terms em inglês."""
        if i18n.idioma() == "en":
            nome = {"privacidade": "privacy", "termos": "terms"}.get(nome, nome)
        return self.url_pagina(nome)

    def cor_categoria(self, codigo: str) -> str:
        return self.cores_categorias.get(codigo, self.cor_primaria)


def _ler_json(caminho: Path) -> dict:
    if not caminho.exists():
        return {}
    with caminho.open(encoding="utf-8") as f:
        return json.load(f)


def carregar_config(pasta: Path = PASTA_CONF) -> Config:
    dados = {**PADRAO, **_ler_json(pasta / "config.json")}
    segredos = _ler_json(pasta / "secrets.json")

    dados["supabase_url"] = (
        os.environ.get("SUPABASE_URL") or segredos.get("supabase_url", "")
    ).rstrip("/")
    dados["supabase_anon_key"] = os.environ.get("SUPABASE_ANON_KEY") or segredos.get(
        "supabase_anon_key", ""
    )

    if not isinstance(dados["dias_agenda"], int) or not 1 <= dados["dias_agenda"] <= 365:
        raise ValueError("dias_agenda tem de ser um número inteiro entre 1 e 365")
    if not dados["categorias"]:
        raise ValueError("config.json tem de ter pelo menos uma categoria")

    campos = Config.__dataclass_fields__
    return Config(**{k: v for k, v in dados.items() if k in campos})
