"""Dashboard local da previsão de churn e da execução genética reproduzível.

Execute: python -m streamlit run streamlit_app.py
"""

import json
from html import escape
from pathlib import Path
from time import perf_counter

import pandas as pd
import streamlit as st

from src.carbon_icons import carbon_icon, status_icon
from src.data import FEATURE_COLUMNS, load_dataset, split_dataset
from src.evaluation import evaluate_test
from src.genetic import GeneticConfig, select_features
from src.model import build_classifier, evaluate_cv
from src.prediction import predict_customer
from src.panel_values import (chromosome_title, generation_axis_ticks, generation_measurement_label, generation_series,
                              impact_values, log_bytes, metric_sections, probability_values, status_values)
from src.workflow_state import (
    fail_attempt, finish_search, new_attempt, record_evaluation,
    record_generation, start_search, view_state,
)
from src.tenure_control import render_tenure_control
from src.client_scroll_cues import mount_client_scroll_cues
from src.example_profiles import (
    MAX_EXAMPLES,
    append_example,
    can_delete_example,
    delete_example,
    initial_examples,
    is_original,
)
from src.ui_data import (
    BILLING_FEATURES,
    INTERNET_FEATURES,
    LABELS,
    PROFILE_FEATURES,
    PROFILE_FILES,
    align_services,
    form_errors,
    format_evaluation_line,
    format_generation_line,
    gene_value_label,
    label_for,
    load_profile,
    model_input,
    options_for,
)

ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
QUICK_FIELD_COLUMNS = (0.55, 0.45)

st.set_page_config(
    page_title="Previsão de cancelamento | Projeto N3",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
/* N3 — sistema monocromático para leitura em projetor.
   Contraste deliberado; gradientes somente como pistas funcionais de rolagem. */
:root {
  color-scheme: dark;
  --n3-font-ui:"Familjen Grotesk","Segoe UI",Arial,sans-serif;
  --n3-bg:#000000; --n3-surface:#0E1013; --n3-control:#17181B;
  --n3-elevated:#202124; --n3-surface-alt:#282A2D;
  --n3-line:#383A3E; --n3-outline:#55585D; --n3-control-outline:#65686D;
  --n3-text:#F5F5F5; --n3-secondary:#D8D8D8; --n3-muted:#B7B7B7;
  --n3-positive:#5FE29A; --n3-negative:#FF6464;
  --n3-field-height:42px; --n3-field-radius:4px;
  --n3-client-action-height:48px;
  --n3-field-fill:#0E1013; --n3-field-action-fill:#0E1013;
  --n3-field-text-size:14px; --n3-field-text-line:18px;
  /* Ajuste óptico uniforme; o controle selecionável usa seu input real. */
  --n3-field-text-shift:-1px;
  --n3-page-pad:12px; --n3-panel-pad:12px;
  --n3-client-content-inset:10px;
  --n3-client-shadow-top:0; --n3-client-shadow-bottom:0;
  /* Uma intensidade e extensão compartilhadas pelas duas extremidades. */
  --n3-client-shadow-length:52px;
  --n3-client-shadow-strong:rgba(0,0,0,.48);
  --n3-client-shadow-soft:rgba(0,0,0,.20);
  --n3-profile-button-size:32px;--n3-profile-button-gap:4px;
}
html, body, #root {height:100%;overflow:hidden!important;background:var(--n3-bg)!important;}
.stApp,[data-testid="stMain"] {height:100dvh!important;overflow:hidden!important;background:var(--n3-bg)!important;}
[data-testid="stHeader"],[data-testid="stDecoration"],[data-testid="stToolbar"] {display:none!important;}
[data-testid="stMainBlockContainer"] {box-sizing:border-box!important;padding:var(--n3-page-pad)!important;max-width:none!important;height:100dvh!important;overflow:hidden!important;}
.stApp {font-family:var(--n3-font-ui)!important;color:var(--n3-text)!important;}
/* Os widgets do Streamlit podem definir tipografia própria via Emotion. */
.stApp :is(button,input,textarea,select,[role="combobox"],[role="tab"],[role="option"]),
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] *,
.stApp [data-testid="stMarkdownContainer"] {
  font-family:var(--n3-font-ui)!important;
}
/* O arquivo local é TrueType variável, com eixo wght de 400 a 700.
   Declarar o formato e a faixa também no CSS evita síntese dos pesos. */
@font-face {font-family:"Familjen Grotesk";src:url("app/static/FamiljenGrotesk-Variable.ttf") format("truetype");font-style:normal;font-weight:400 700;font-display:swap;}
/* Logs e bits continuam monoespaçados para manter as colunas alinhadas. */
@font-face {font-family:"IBM Plex Mono";src:url("app/static/IBMPlexMono-Regular.ttf") format("truetype");font-style:normal;font-weight:400;font-display:swap;}
@font-face {font-family:"Cascadia Mono";src:url("app/static/CascadiaMono-Variable.ttf") format("truetype");font-style:normal;font-weight:200 700;font-display:swap;}
.stApp .churn-bit {font-family:"IBM Plex Mono",Consolas,"Liberation Mono",monospace!important;font-weight:400!important;}
.stApp .churn-console-lines,
.stApp .churn-console-lines *,
.stApp .n3-terminal-log {
  font-family:"Cascadia Mono",Consolas,"Liberation Mono",monospace!important;
  font-weight:400!important;
}
.st-key-dashboard-shell {height:calc(100dvh - var(--n3-page-pad) - var(--n3-page-pad));width:100%;max-width:1680px;margin:auto;overflow:hidden;}
/* A linha externa e seus wrappers são controlados; o Streamlit cria alturas automáticas. */
.st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) {
  /* Âncoras da viewport: impedir altura herdada da grade em janelas menores. */
  position:fixed!important;top:var(--n3-page-pad)!important;right:var(--n3-page-pad)!important;
  bottom:var(--n3-page-pad)!important;left:var(--n3-page-pad)!important;
  box-sizing:border-box!important;display:grid!important;
  grid-template-columns:366px minmax(0,1fr)!important;
  gap:12px!important;width:auto!important;height:auto!important;
  min-height:0!important;max-height:none!important;overflow:hidden!important;
}
.st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"] {
  box-sizing:border-box!important;width:100%!important;min-width:0!important;height:100%!important;min-height:0!important;overflow:hidden!important;
}
.st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"],
.st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] {
  box-sizing:border-box!important;display:block!important;width:100%!important;height:100%!important;max-height:100%!important;min-height:0!important;overflow:hidden!important;
}
.st-key-dashboard-client,.st-key-dashboard-workspace {
  box-sizing:border-box!important;min-width:0!important;min-height:0!important;
  width:100%!important;height:100%!important;max-height:100%!important;
  background:var(--n3-surface)!important;border:1px solid var(--n3-surface-alt)!important;
  border-radius:6px!important;padding:var(--n3-panel-pad)!important;overflow:hidden!important;
}
/* Durante o treino, uma cobertura escura ocupa todo o Cliente e
   impede interação com campos, abas, perfis e botão. Usa a mesma opacidade
   da sombra de rolagem; inert é aplicado pelo observador JS para bloquear
   também teclado, foco e tecnologias de entrada alternativas. */
.st-key-dashboard-client[data-n3-interaction-locked="true"]::after {
  content:"";position:absolute;inset:1px;z-index:20;
  border-radius:5px;background:var(--n3-client-shadow-strong);
  pointer-events:auto;touch-action:none;
}
.st-key-dashboard-client {
  position:relative!important;display:grid!important;
  grid-template-columns:minmax(0,1fr)!important;
  grid-template-rows:20px minmax(0,1fr) auto!important;
  gap:var(--n3-panel-pad)!important;align-content:stretch!important;
  /* Uma única coluna ocupa todo o painel, inclusive a faixa do título.
     Evita que o grid implícito se ajuste à largura do conteúdo rolável. */
  container-name:n3-client;container-type:inline-size;
}
.st-key-dashboard-client > [data-testid="stLayoutWrapper"] {min-width:0!important;min-height:0!important;}
/* Camada de rolagem e máscaras: o topo acompanha a janela de conteúdo,
   enquanto o rodapé permanece fixo na grade do painel. */
.st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-fields) {
  position:relative!important;z-index:1!important;
  height:100%!important;max-height:100%!important;overflow:hidden!important;
}
/* Campos e rodapé compartilham a mesma geometria horizontal. As calhas
   bilaterais compensam scrollbars clássicas; o padding cobre as sobrepostas. */
.st-key-dashboard-client-fields,
.st-key-dashboard-client-footer {
  box-sizing:border-box!important;min-width:0!important;width:100%!important;
  scrollbar-gutter:stable both-edges!important;
  padding-inline:var(--n3-client-content-inset)!important;
}
.st-key-dashboard-client-fields {
  height:100%!important;max-height:100%!important;min-height:0!important;
  overflow-y:auto!important;overflow-x:hidden!important;
  scrollbar-width:thin!important;
  scrollbar-color:var(--n3-outline) transparent!important;
}
/* O gradiente superior começa na primeira linha realmente rolável, após o
   espaçamento do título, para cobrir os campos que passam por baixo dele. */
.st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-fields)::before {
  content:"";position:absolute;top:0;left:0;right:0;
  height:var(--n3-client-shadow-length);z-index:2;pointer-events:none;
  background:linear-gradient(to bottom,
    var(--n3-client-shadow-strong) 0%,var(--n3-client-shadow-soft) 48%,rgba(0,0,0,0) 100%);
  opacity:var(--n3-client-shadow-top,0);transition:opacity .16s ease-out;
}
/* O gradiente pertence ao wrapper fixo: o botão pode manter as calhas e
   overflow:hidden sem recortar a sombra projetada sobre os campos. */
.st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-footer) {
  position:relative!important;z-index:3!important;overflow:visible!important;
}
/* overflow:hidden reserva calhas também sem scrollbar visível.
   A sombra fica no wrapper externo, preservando sua projeção superior. */
.st-key-dashboard-client-footer {
  position:relative!important;height:auto!important;
  overflow:hidden!important;scrollbar-width:thin!important;
  padding-top:8px;border-top:0!important;
}
.st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-footer)::before {
  content:"";position:absolute;bottom:100%;left:0;right:0;
  height:var(--n3-client-shadow-length);pointer-events:none;
  background:linear-gradient(to top,
    var(--n3-client-shadow-strong) 0%,var(--n3-client-shadow-soft) 48%,rgba(0,0,0,0) 100%);
  opacity:var(--n3-client-shadow-bottom,0);transition:opacity .16s ease-out;
}
@media(prefers-reduced-motion:reduce) {
  .st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-footer)::before,
  .st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-fields)::before {
    transition:none!important;
  }
}
/* Identificadores discretos, centralizados dentro dos painéis e sem traços. */
.churn-panel-heading {
  display:block!important;box-sizing:border-box!important;width:100%!important;
  height:20px!important;margin:0!important;padding:0!important;
  font-size:16px!important;line-height:20px!important;font-weight:600!important;
  letter-spacing:0!important;white-space:nowrap!important;
  text-align:center!important;color:var(--n3-muted)!important;
}
/* Streamlit 1.67: st.selectbox usa React Aria Group/Input/Button.
   O seletor antigo [data-baseweb="select"] não existe nesta versão.
   Seletores e entradas numéricas compartilham geometria e tipografia. */
.st-key-dashboard-client [data-testid="stWidgetLabel"] {
  box-sizing:border-box!important;display:flex!important;align-items:center!important;
  height:20px!important;min-height:20px!important;max-height:20px!important;
  padding:0!important;margin:0 0 6px!important;
}
.st-key-dashboard-client [data-testid="stWidgetLabel"] p,
.st-key-dashboard-client label p {
  font-size:15px!important;line-height:20px!important;font-weight:400!important;
  color:var(--n3-secondary)!important;margin:0!important;
  transform:translateY(var(--n3-field-text-shift))!important;
}
.st-key-dashboard-client [data-testid="stVerticalBlock"] {gap:.65rem;}
.st-key-dashboard-client-fields [data-testid="stVerticalBlock"] {gap:.62rem;}
.st-key-dashboard-client [data-testid="stSelectbox"] [role="group"],
.st-key-dashboard-client [data-testid="stNumberInput"]
  :is([data-testid="stNumberInputContainer"],[data-baseweb="input"]) {
  box-sizing:border-box!important;width:100%!important;
  height:var(--n3-field-height)!important;min-height:var(--n3-field-height)!important;
  max-height:var(--n3-field-height)!important;
  display:flex!important;align-items:center!important;overflow:hidden!important;
  background:var(--n3-field-fill)!important;border:1px solid var(--n3-control-outline)!important;
  border-radius:var(--n3-field-radius)!important;
  outline:none!important;box-shadow:none!important;
}
/* Os seletores só recebem borda clara enquanto a lista está expandida.
   Após escolher uma opção ou fechar com Esc, aria-expanded volta a false
   mesmo que o Streamlit mantenha foco DOM no combobox.
   Campos numéricos preservam o contrato separado de :focus-within. */
.st-key-dashboard-client [data-testid="stSelectbox"]
  [role="group"]:has([aria-expanded="true"]),
.st-key-dashboard-client [data-testid="stNumberInput"]
  :is([data-testid="stNumberInputContainer"],[data-baseweb="input"]):focus-within {
  border-color:var(--n3-text)!important;
  outline:none!important;box-shadow:none!important;
}
.st-key-dashboard-client [data-testid="stSelectbox"] input[role="combobox"] {
  box-sizing:border-box!important;flex:1 1 auto!important;width:0!important;
  min-width:0!important;height:calc(var(--n3-field-height) - 2px)!important;
  min-height:0!important;max-height:none!important;
  padding:0 10px!important;border:0!important;border-radius:0!important;
  box-shadow:none!important;outline:0!important;background:transparent!important;
  color:var(--n3-text)!important;font-family:var(--n3-font-ui)!important;
  font-size:var(--n3-field-text-size)!important;line-height:var(--n3-field-text-line)!important;font-weight:400!important;
  transform:translateY(var(--n3-field-text-shift))!important;
}
.st-key-dashboard-client [data-testid="stNumberInput"] input {
  box-sizing:border-box!important;min-width:0!important;
  height:calc(var(--n3-field-height) - 2px)!important;min-height:0!important;
  padding:0 10px!important;background:transparent!important;
  border:0!important;border-radius:0!important;box-shadow:none!important;
  color:var(--n3-text)!important;font-family:var(--n3-font-ui)!important;
  font-size:var(--n3-field-text-size)!important;line-height:var(--n3-field-text-line)!important;font-weight:400!important;
  transform:translateY(var(--n3-field-text-shift))!important;
}
.st-key-dashboard-client [data-n3-invalid="true"] [data-testid="stWidgetLabel"] p,
.st-key-dashboard-client [data-n3-invalid="true"] label p {
  color:#79A9F5!important;
}
.st-key-dashboard-client [data-testid="stSelectbox"][data-n3-invalid="true"] [role="group"],
.st-key-dashboard-client [data-testid="stNumberInput"][data-n3-invalid="true"]
  :is([data-testid="stNumberInputContainer"],[data-baseweb="input"]) {
  border-color:#79A9F5!important;
}
.st-key-dashboard-client-footer a.n3-validation-jump {
  color:#79A9F5!important;font-size:12px;line-height:17px;
  display:inline-flex;align-items:center;min-height:24px;text-decoration:underline;
}
.st-key-dashboard-client-footer a.n3-validation-jump:focus-visible {
  outline:2px solid #79A9F5;outline-offset:2px;
}
/* O botão real de expansão é o StyledOpenButton do Streamlit.
   Estilizar o próprio botão garante que o hover seja visível. */
.st-key-dashboard-client [data-testid="stSelectbox"] button[aria-haspopup="listbox"] {
  box-sizing:border-box!important;flex:0 0 32px!important;
  width:32px!important;min-width:32px!important;
  height:calc(var(--n3-field-height) - 2px)!important;min-height:0!important;
  display:flex!important;align-items:center!important;justify-content:center!important;
  padding:0!important;border:0!important;border-radius:0!important;
  background:var(--n3-field-action-fill)!important;color:var(--n3-secondary)!important;
  cursor:pointer!important;transition:background-color .12s ease!important;
}
.st-key-dashboard-client [data-testid="stSelectbox"] button[aria-haspopup="listbox"]:hover {
  background:var(--n3-elevated)!important;
}
/* Os botões internos herdam o indicador de foco da borda da caixa. */
.st-key-dashboard-client [data-testid="stSelectbox"] button[aria-haspopup="listbox"]:focus-visible,
.st-key-dashboard-client [data-testid="stNumberInput"] button:focus-visible {
  outline:none!important;box-shadow:none!important;
}
/* A lista do st.selectbox é um Popover do React Aria, inserido em um
   portal separado do botão. A seta só inicia a transição DEPOIS que esse
   popover é montado; o clique e a abertura nativa não aguardam a rotação. */
.st-key-dashboard-client [data-testid="stSelectbox"] button[aria-haspopup="listbox"] svg {
  color:inherit!important;
  transform-origin:center center!important;
  transform:rotate(0deg)!important;
  transition:transform .16s ease-in-out!important;
}
body:has([data-testid="stSelectboxVirtualDropdown"])
  .st-key-dashboard-client [data-testid="stSelectbox"]
  [role="group"]:has([aria-expanded="true"]) button[aria-haspopup="listbox"] svg {
  transform:rotate(180deg)!important;
}
@media(prefers-reduced-motion:reduce) {
  .st-key-dashboard-client [data-testid="stSelectbox"] button[aria-haspopup="listbox"] svg {
    transition:none!important;
  }
}
.st-key-dashboard-client [data-testid="stNumberInput"] button {
  box-sizing:border-box!important;min-width:32px!important;width:32px!important;
  height:calc(var(--n3-field-height) - 2px)!important;min-height:0!important;
  padding:0!important;display:flex!important;align-items:center!important;
  justify-content:center!important;background:var(--n3-field-action-fill)!important;
  border:0!important;border-radius:0!important;color:var(--n3-secondary)!important;
}
/* A cor acompanha o último movimento real do ponteiro; a remoção da marca
   no pointerdown evita hover obsoleto no botão vizinho após um rerun. */
.st-key-dashboard-client [data-testid="stNumberInput"]
  button[data-n3-pointer-hover="true"]:not(:disabled) {
  background:var(--n3-elevated)!important;
}
.st-key-dashboard-client-footer [data-testid="stButton"] button[kind="primary"],
.st-key-dashboard-client-footer button {
  height:var(--n3-client-action-height)!important;
  min-height:var(--n3-client-action-height)!important;
  background:var(--n3-text)!important;color:#000!important;
  border:1px solid var(--n3-text)!important;border-radius:var(--n3-field-radius)!important;
  font-family:var(--n3-font-ui)!important;
  font-size:var(--n3-field-text-size)!important;
  line-height:var(--n3-field-text-line)!important;font-weight:600!important;
}
.st-key-dashboard-client-footer [data-testid="stButton"] button p {
  font-family:inherit!important;font-size:inherit!important;
  line-height:inherit!important;font-weight:inherit!important;
}
/* O hover fica desarmado ao terminar o processamento enquanto o ponteiro
   permanece sobre o botão. A saída do ponteiro o habilita novamente. */
.st-key-dashboard-client-footer button:hover:not(:disabled):not([data-n3-hover-ready="false"]) {
  background:var(--n3-secondary)!important;border-color:var(--n3-secondary)!important;
}
/* O estado ocupado é cinza médio, separado do hover cinza-claro. */
.st-key-dashboard-client-footer [data-testid="stButton"] button[kind="primary"]:disabled,
.st-key-dashboard-client-footer button:disabled {
  background:var(--n3-outline)!important;border-color:var(--n3-outline)!important;
  color:var(--n3-text)!important;opacity:1!important;cursor:default!important;
}
/* As reticências evoluem somente no navegador, com largura reservada para
   não deslocar o texto. A legenda sem pontos continua acessível no botão. */
.st-key-dashboard-client-footer button[data-n3-prediction-state="running"] p::after {
  content:".";
  display:inline-block;min-width:1.7em;text-align:left;white-space:pre;
  font-family:inherit!important;font-size:inherit!important;line-height:inherit!important;
  animation:n3-calculating-ellipsis 1.35s linear infinite;
}
@keyframes n3-calculating-ellipsis {
  0%,32.99% {content:".";}
  33%,65.99% {content:"..";}
  66%,100% {content:"...";}
}
@media(prefers-reduced-motion:reduce) {
  .st-key-dashboard-client-footer button[data-n3-prediction-state="running"] p::after {
    animation:none!important;content:"...";
  }
}
.st-key-dashboard-client-footer button:focus-visible {
  outline:2px solid var(--n3-bg)!important;outline-offset:-4px!important;
}
.st-key-dashboard-client-fields button[kind="tertiary"],
.st-key-dashboard-client-fields button {font-size:14px!important;color:var(--n3-secondary)!important;}
/* Perfis e ações pertencem a uma única linha alinhada verticalmente.
   Apenas números e '+' são circulares. Restaurar e Excluir são quadrados
   com os mesmos tokens e dimensões, sem ajustes individuais de posição. */
.churn-profile-label {
  display:block;min-height:20px;margin:0 0 6px;padding:0;
  font-size:15px;line-height:20px;color:var(--n3-text);font-weight:400;
  transform:translateY(var(--n3-field-text-shift));
}
.st-key-dashboard-profile-picker {box-sizing:border-box!important;min-width:0!important;width:100%!important;}
.st-key-dashboard-profile-picker [data-testid="stMarkdownContainer"]:has(.churn-profile-label) {
  margin:0!important;padding:0!important;
}
/* Ações ocupam duas células fixas; os cinco perfis usam o espaço restante.
   As proporções padrão de st.columns deixam o quinto perfil fora da coluna
   e recortam o botão Excluir em painéis de 300px. */
.st-key-dashboard-profile-picker [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-profile-choices):has(.st-key-dashboard-profile-actions) {
  display:grid!important;
  grid-template-columns:minmax(0,1fr) calc(2 * var(--n3-profile-button-size) + var(--n3-profile-button-gap))!important;
  align-items:center!important;column-gap:var(--n3-profile-button-gap)!important;
}
.st-key-dashboard-profile-picker [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-profile-choices):has(.st-key-dashboard-profile-actions) > [data-testid="stColumn"] {
  box-sizing:border-box!important;min-width:0!important;width:100%!important;
  max-width:none!important;flex:none!important;
}
.st-key-dashboard-profile-choices,
.st-key-dashboard-profile-actions {
  box-sizing:border-box!important;min-width:0!important;width:100%!important;
  height:42px!important;min-height:42px!important;
  display:flex!important;align-items:center!important;
}
.st-key-dashboard-profile-choices > [data-testid="stVerticalBlock"],
.st-key-dashboard-profile-actions > [data-testid="stVerticalBlock"] {
  min-width:0!important;width:100%!important;
}
.st-key-dashboard-profile-choices [data-testid="stHorizontalBlock"],
.st-key-dashboard-profile-actions [data-testid="stHorizontalBlock"] {
  display:flex!important;gap:var(--n3-profile-button-gap)!important;
  align-items:center!important;flex-wrap:nowrap!important;width:100%!important;
}
/* Impede scrollLeft automático ao clicar no quinto exemplo, que recortava o primeiro. */
.st-key-dashboard-profile-choices [data-testid="stHorizontalBlock"] {justify-content:flex-start!important;overflow:visible!important;}
.st-key-dashboard-profile-actions [data-testid="stHorizontalBlock"] {justify-content:flex-end!important;}
.st-key-dashboard-profile-choices [data-testid="stColumn"],
.st-key-dashboard-profile-actions [data-testid="stColumn"] {
  flex:0 0 var(--n3-profile-button-size)!important;
  box-sizing:border-box!important;min-width:var(--n3-profile-button-size)!important;
  max-width:var(--n3-profile-button-size)!important;width:var(--n3-profile-button-size)!important;
}
.st-key-dashboard-profile-choices [data-testid="stButton"] button,
.st-key-dashboard-profile-actions [data-testid="stButton"] button {
  box-sizing:border-box!important;
  width:var(--n3-profile-button-size)!important;min-width:var(--n3-profile-button-size)!important;
  max-width:var(--n3-profile-button-size)!important;
  height:var(--n3-profile-button-size)!important;min-height:var(--n3-profile-button-size)!important;
  max-height:var(--n3-profile-button-size)!important;
  padding:0!important;border:1px solid var(--n3-outline)!important;
  display:flex!important;align-items:center!important;justify-content:center!important;
  background:var(--n3-field-fill)!important;color:var(--n3-secondary)!important;
}
.st-key-dashboard-profile-choices [data-testid="stButton"] button {
  border-radius:50%!important;font-size:14px!important;font-weight:600!important;
  line-height:1!important;font-variant-numeric:tabular-nums!important;
}
.st-key-dashboard-profile-actions [data-testid="stButton"] button {
  position:relative!important;border-radius:var(--n3-field-radius)!important;
}
.st-key-dashboard-profile-choices [data-testid="stButton"] button:hover,
.st-key-dashboard-profile-actions [data-testid="stButton"] button:hover:not(:disabled) {
  background:var(--n3-elevated)!important;color:var(--n3-text)!important;
}
.st-key-dashboard-profile-choices [data-testid="stButton"] button[kind="primary"] {
  border-color:var(--n3-text)!important;color:var(--n3-text)!important;
  background:var(--n3-elevated)!important;
}
.st-key-dashboard-profile-actions [data-testid="stButton"] button:disabled {
  background:var(--n3-surface)!important;color:var(--n3-outline)!important;
  border-color:var(--n3-outline)!important;opacity:.65!important;cursor:default!important;
}
.st-key-dashboard-profile-choices [data-testid="stButton"] button:focus-visible,
.st-key-dashboard-profile-actions [data-testid="stButton"] button:focus-visible {
  outline:2px solid var(--n3-text)!important;outline-offset:2px!important;
}
.st-key-dashboard-profile-actions [data-testid="stButton"] button > div {
  position:static!important;margin:0!important;padding:0!important;
}
.st-key-dashboard-profile-actions [data-testid="stIconMaterial"] {
  position:absolute!important;left:50%!important;top:50%!important;
  transform:translate(-50%,-50%)!important;box-sizing:border-box!important;
  display:flex!important;align-items:center!important;justify-content:center!important;
  width:calc(var(--n3-profile-button-size) * .64)!important;
  height:calc(var(--n3-profile-button-size) * .64)!important;
  margin:0!important;padding:0!important;line-height:1!important;
  font-size:calc(var(--n3-profile-button-size) * .64)!important;
  text-align:center!important;
}
.st-key-dashboard-profile-actions [data-testid="stButton"] button p {
  position:absolute!important;width:1px!important;height:1px!important;
  overflow:hidden!important;clip-path:inset(50%)!important;white-space:nowrap!important;
}
@media(max-width:1150px) {
  :root {--n3-profile-button-size:28px;--n3-profile-button-gap:3px;}
}
@media(max-width:900px) {
  :root {--n3-profile-button-size:26px;--n3-profile-button-gap:2px;}
}
/* Área analítica: cinco seções com função definida, uma só superfície principal. */
.st-key-dashboard-workspace {
  display:grid!important;grid-template-rows:auto auto minmax(150px,1fr) auto minmax(116px,19dvh)!important;
  gap:var(--n3-panel-pad)!important;align-content:stretch!important;
}
.st-key-dashboard-workspace > [data-testid="stLayoutWrapper"] {min-width:0!important;min-height:0!important;overflow:hidden!important;}
.st-key-dashboard-analysis-section {height:100%!important;min-height:0!important;overflow:hidden!important;}
.st-key-dashboard-selection-section {display:grid!important;grid-template-columns: minmax(0,1fr) minmax(0,1fr)!important;gap:22px!important;min-height:0!important;overflow:hidden!important;align-items:start;}
.st-key-dashboard-monitor-section {height:100%!important;min-height:0!important;overflow:auto!important;scrollbar-color:var(--n3-outline) transparent;scrollbar-width:thin;}
.st-key-dashboard-workspace > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-analysis-section),
.st-key-dashboard-workspace > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-monitor-section) {height:100%!important;min-height:0!important;overflow:hidden!important;}
.n3-status {box-sizing:border-box;display:flex;align-items:stretch;height:90px;min-height:90px;background:var(--n3-surface);border:1px solid var(--n3-surface-alt);border-radius:6px;overflow:hidden;}
.n3-status-primary {display:flex;flex:1 1 auto;min-width:0;align-items:stretch;}
.n3-status-identity {display:flex;align-items:center;gap:12px;flex:0 0 257px;min-width:0;padding:0 5px 0 19px;position:relative;}
.n3-status-identity > div {min-width:0;display:flex;flex-direction:column;gap:3px;}
.n3-status-icon {flex:0 0 42px;width:42px;height:42px;display:block;color:inherit;}
.n3-status-icon svg {display:block;width:42px;height:42px;}
.n3-status-identity {color:var(--n3-muted);}
.n3-status-identity.is-running {color:var(--n3-text);}
.n3-status-identity.is-negative {color:var(--n3-negative);}
.n3-status-identity.is-positive {color:var(--n3-positive);}
.n3-status-identity.is-error {color:#E94B75;}
.n3-status-identity.is-invalid {color:#79A9F5;}
.n3-status-identity.is-stale {color:#E6C35C;}
.n3-status-title {font-size:16px;font-weight:600;line-height:22px;color:inherit;overflow-wrap:anywhere;}
.n3-status-note {font-size:12px;font-weight:400;color:var(--n3-muted);line-height:17px;}
.n3-status-time {font-size:14px;line-height:20px;font-weight:500;white-space:nowrap;}
.n3-status-progress {flex:1 1 auto;min-width:0;position:relative;padding:9px 20px 0;}
.n3-status-progress::before,.n3-status-stat::before {content:"";position:absolute;left:0;top:50%;height:56px;width:1px;transform:translateY(-50%);background:var(--n3-surface-alt);}
.n3-status-progress-head {display:flex;align-items:center;gap:2px;height:37px;}
.n3-status-generations {flex:0 0 40px;font-size:28px;font-weight:600;line-height:37px;font-variant-numeric:tabular-nums;color:var(--n3-text);}
.n3-status-total {flex:0 0 48px;font-size:18px;font-weight:500;line-height:26px;color:var(--n3-muted);}
.n3-status-progress-label {flex:1;min-width:0;text-align:right;font-size:12px;font-weight:400;line-height:16px;color:var(--n3-muted);}
.n3-status-segments {display:grid;grid-template-columns:repeat(15,minmax(0,1fr));gap:2px;margin-top:12px;}
.n3-status-segments span {height:10px;background:var(--n3-line);border-radius:2px;}
.n3-status-segments span.is-done {background:var(--n3-text);}
.n3-status-indicators {display:flex;flex:0 0 274px;min-width:0;}
.n3-status-stat {position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-width:0;}
.n3-status-stat:first-child {flex:0 0 131px;}
.n3-status-stat:last-child {flex:1 1 auto;padding-right:8px;}
.n3-status-number {font-size:22px;font-weight:600;line-height:29px;font-variant-numeric:tabular-nums;color:var(--n3-text);}
.n3-status-feature-values {display:flex;align-items:center;gap:7px;}
.n3-status-reduction {font-size:12px;font-weight:500;line-height:18px;color:var(--n3-muted);}
/* Figma 4:2 / 5:182: valor em y=16, rótulo em y=48.
   O contorno de 1 px integra a altura externa de 90 px. */
@media(min-width:1366px) {
  .n3-status-stat {justify-content:flex-start;padding-top:15px;}
}
@media(max-width:1365px) {
  .n3-status {flex-direction:column;height:150px;min-height:150px;}
  .n3-status-primary {flex:0 0 86px;align-items:center;}
  .n3-status-identity {flex-basis:258px;height:70px;padding-left:20px;}
  .n3-status-progress {height:70px;padding-top:2px;}
  .n3-status-indicators {flex:1 1 auto;border-top:1px solid var(--n3-line);}
  .n3-status-stat:first-child,.n3-status-stat:last-child {flex:1 1 0;padding:0;}
  .n3-status-stat:first-child::before {display:none;}
  .n3-status-stat:last-child::before {height:42px;}
}
@media(max-width:699px) {
  .n3-status {height:205px;min-height:205px;}
  .n3-status-primary {flex:0 0 140px;flex-direction:column;align-items:stretch;}
  .n3-status-identity {flex:0 0 70px;}
  .n3-status-progress {flex:0 0 70px;padding-top:2px;}
  .n3-status-progress::before {display:none;}
}
@media(min-width:700px) and (max-width:1365px) {
  /* O texto da fase pode ter duas linhas, mantendo o cabeçalho de 37 px. */
  .n3-status-progress-label {overflow-wrap:anywhere;}
}
.n3-risk-scale {display:flex;justify-content:space-between;font-size:12px;color:var(--n3-muted);font-variant-numeric:tabular-nums;margin-top:5px;}
.n3-risk-track {position:relative;height:10px;margin-top:10px;background:linear-gradient(to right,#222A25 0 50%,#2C2324 50% 100%);border-radius:3px;}
.n3-risk-fill {height:100%;border-radius:3px;background:var(--n3-positive);}
.n3-risk-fill.is-negative {background:var(--n3-negative);}
.n3-risk-threshold {position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--n3-secondary);z-index:1;}
.n3-prob-suffix {font-size:24px;}
.churn-prediction-value.is-unavailable {font-size:24px;overflow-wrap:anywhere;line-height:1.5;}
.churn-comparison .churn-models {gap:16px;}
.churn-comparison .churn-model {box-sizing:border-box;min-height:146px;background:var(--n3-control);border:1px solid var(--n3-line);border-radius:6px;padding:12px 20px;}
.churn-comparison .churn-model+.churn-model {border:1px solid var(--n3-line);padding:12px 20px;}
@media(max-width:1150px) {
  .churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {padding:10px 12px;}
}
@media(max-width:620px) {
  .churn-comparison .churn-models {gap:8px;}
  .churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {padding:8px;}
  .churn-prediction-value.is-unavailable {font-size:16px;}
}
/* Predição: dois resultados em uma comparação contínua. */
.churn-comparison {margin:0;padding:0 0 12px;border-bottom:1px solid var(--n3-line);}
.churn-section-top {display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:0 0 8px;min-width:0;}
.churn-section-top h3 {font-size:16px;font-weight:600;line-height:1.35;margin:0;color:var(--n3-text);}
.churn-state {font-size:13px;color:var(--n3-muted);white-space:nowrap;}
.churn-state.is-error {color:var(--n3-negative);}
.churn-models {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0;}
.churn-model {min-width:0;padding:0 18px 0 0;}
.churn-model + .churn-model {border-left:1px solid var(--n3-line);padding:0 0 0 22px;}
.churn-model-name {font-size:16px;font-weight:600;color:var(--n3-secondary);line-height:1.3;}
.churn-model-detail {font-size:13px;color:var(--n3-muted);line-height:1.4;}
.churn-prediction-value {font-size:36px;font-weight:650;letter-spacing:-.025em;line-height:1.2;color:var(--n3-text);font-variant-numeric:tabular-nums;margin-top:4px;}
.churn-outcome {font-size:15px;line-height:1.3;color:var(--n3-secondary);font-weight:600;}
.churn-outcome.is-positive {color:var(--n3-positive);}
.churn-outcome.is-negative {color:var(--n3-negative);}
/* Gráfico SVG: fonte fora do vetor para não encolher com a escala. */
.churn-chart {height:100%;min-height:0;display:flex;flex-direction:column;border-bottom:1px solid var(--n3-line);padding:2px 0 10px;}
.churn-chart-plot {display:flex;gap:8px;flex:1;min-height:100px;}
.churn-chart-axis-y {width:33px;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-end;padding-bottom:20px;font-size:13px;color:var(--n3-secondary);font-variant-numeric:tabular-nums;}
.churn-chart-plot-main {flex:1;min-width:0;display:flex;flex-direction:column;}
.churn-chart-svg {width:100%;flex:1;min-height:80px;display:block;overflow:visible;}
.churn-chart-grid line {stroke:var(--n3-line);stroke-width:1.4;vector-effect:non-scaling-stroke;}
.churn-chart-line {fill:none;stroke:var(--n3-text);stroke-width:2.6;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke;}
.churn-chart-axis-x {display:flex;justify-content:space-between;color:var(--n3-secondary);font-size:13px;font-variant-numeric:tabular-nums;margin-top:3px;}
.churn-chart-caption {color:var(--n3-muted);font-size:13px;line-height:1.35;min-height:17px;margin:4px 0 0 41px;}
/* Cartões do resumo inferior, com a mesma superfície dos resultados. */
.churn-chart,.churn-chromosome,.n3-impact,.st-key-dashboard-monitor-section {
  box-sizing:border-box;background:var(--n3-control);border:1px solid var(--n3-line);
  border-radius:6px;padding:12px 14px;
}
.churn-chart .churn-section-top {align-items:center;flex-wrap:wrap;gap:4px 12px;}
.n3-chart-legend {display:flex;gap:14px;align-items:center;font-size:12px;color:var(--n3-secondary);}
.n3-chart-legend span {display:inline-flex;gap:5px;align-items:center;}
.n3-chart-legend i {width:18px;height:2px;background:var(--n3-text);display:inline-block;}
.n3-chart-legend .n3-f1-key {background:#A6A9AE;}
.churn-chart-line.n3-f1-line {stroke:#A6A9AE;stroke-width:1.8;stroke-dasharray:5 4;}
.n3-chart-point {outline:none;cursor:help;}
.n3-chart-point:focus-visible .n3-chart-dot {stroke:#79A9F5;stroke-width:2;vector-effect:non-scaling-stroke;}
.n3-chart-dot {fill:var(--n3-text);}
.churn-chromosome .churn-bits {grid-template-columns:repeat(10,minmax(0,22px));gap:2px;justify-content:center;}
.churn-chromosome .churn-bit {height:29px;cursor:help;font-weight:500;}
.churn-bit:focus-visible {outline:2px solid #79A9F5;outline-offset:1px;}
.churn-chromosome .churn-section-top {flex-wrap:wrap;gap:4px;}
.n3-impact .churn-metrics {gap:6px;}
.n3-impact .churn-metric dt {white-space:normal;}
.n3-impact .churn-metric dd {font-size:18px;white-space:normal;}
.n3-impact .is-negative {color:var(--n3-negative);}
.n3-impact .is-positive {color:var(--n3-positive);}
.n3-impact .n3-workspace-link {display:block;margin-top:10px;padding-top:9px;border-top:1px solid var(--n3-line);}
.n3-impact .churn-technical-note {min-height:30px;}
/* Características e resultados técnicos: nenhuma fila de KPI aninhados. */
.churn-chromosome {min-width:0;}
.churn-selection-count {font-size:15px;font-weight:600;color:var(--n3-text);font-variant-numeric:tabular-nums;white-space:nowrap;}
.churn-bits {display:grid;grid-template-columns:repeat(19,minmax(0,1fr));gap:3px;min-width:0;}
.churn-bit {height:26px;min-width:0;display:flex;align-items:center;justify-content:center;border-radius:2px;background:var(--n3-elevated);color:var(--n3-muted);font:600 12px/1 Consolas,"Liberation Mono",monospace;}
.churn-bit.is-on {color:#000;background:var(--n3-text);}
.churn-chromosome-note {font-size:12px;color:var(--n3-muted);margin-top:5px;}
.churn-metrics {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0;}
.churn-metric {min-width:0;}
.churn-metric dt {font-size:13px;color:var(--n3-secondary);white-space:nowrap;}
.churn-metric dd {font-size:20px;color:var(--n3-text);font-weight:600;margin:3px 0 0;white-space:nowrap;font-variant-numeric:tabular-nums;}
.churn-technical-note {font-size:12px;line-height:1.4;color:var(--n3-muted);margin-top:7px;}
/* Monitor: monoespaçada, conteúdo mais recente primeiro, largura estável. */
.churn-monitor-title {font-size:16px;font-weight:600;color:var(--n3-text);line-height:1.3;margin:0;}
.churn-phase {font-size:13px;color:var(--n3-secondary);}
.churn-console {background:var(--n3-control);border-top:1px solid var(--n3-line);margin-top:4px;}
.churn-console-lines {max-height:66px;min-height:42px;overflow-y:auto;overflow-x:hidden;padding:5px 2px;scrollbar-width:thin;scrollbar-color:var(--n3-outline) transparent;font:13px/1.4 Consolas,"Liberation Mono",monospace;color:var(--n3-secondary);overflow-wrap:anywhere;}
.churn-log-line {display:block;white-space:pre-wrap;}
.churn-log-line.is-result {color:var(--n3-text);font-weight:600;}
.churn-log-line.is-step {color:var(--n3-secondary);}
.st-key-dashboard-monitor-section [data-testid="stVerticalBlock"] {gap:.18rem!important;}
.st-key-dashboard-workspace [data-testid="stProgress"] {margin:1px 0!important;}
.st-key-dashboard-workspace [data-testid="stProgress"] p {font-size:12px!important;color:var(--n3-muted)!important;}
.st-key-dashboard-monitor-section button[kind="tertiary"] {font-size:13px!important;color:var(--n3-secondary)!important;min-height:26px!important;padding:0 4px!important;}
@media(max-width:1150px) {
   .churn-prediction-value {font-size:32px;}
  .st-key-dashboard-selection-section {gap:12px!important;}
  .churn-bit {height:24px;font-size:11px;}
  .churn-metric dd {font-size:18px;}
}
@media(max-width:900px) {
  :root {--n3-page-pad:12px;--n3-panel-pad:12px;}
  .st-key-dashboard-selection-section {grid-template-columns:1fr!important;overflow-y:auto!important;}
  .churn-model-name {font-size:15px;}
  .churn-prediction-value {font-size:27px;}
  .churn-bits {gap:2px;}
}
@media(max-height:760px) and (min-width:621px) {
  .st-key-dashboard-workspace {grid-template-rows:auto auto minmax(105px,1fr) auto minmax(90px,16dvh)!important;}
  .churn-model-detail {font-size:12px;}
  .churn-prediction-value {font-size:32px;}
  .churn-comparison {padding-bottom:7px;}
  .churn-console-lines {max-height:52px;min-height:32px;}
  .churn-chart-caption {font-size:12px;}
  .churn-section-top {margin-bottom:5px;}
  .churn-bit {height:23px;}
}
@media(max-width:620px) {
  :root {
    --n3-page-pad:12px;--n3-panel-pad:12px;
    --n3-client-action-height:48px;
  }
  .churn-panel-heading {font-size:14px!important;}
  .churn-comparison {padding-bottom:7px;}
  .churn-section-top h3 {font-size:14px;}
  .churn-model-name {font-size:14px;}
  .churn-model-detail {font-size:12px;}
  .churn-model {padding-right:10px;}
  .churn-model+.churn-model {padding-left:10px;}
  .churn-prediction-value {font-size:26px;}
  .churn-outcome {font-size:13px;}
  .churn-chart-plot {min-height:65px;}
  .churn-chart-axis-y,.churn-chart-axis-x {font-size:12px;}
  .churn-chart-caption {font-size:12px;}
  .st-key-dashboard-selection-section {display:block!important;overflow-y:auto!important;}
  .churn-monitor-title {font-size:14px;}
  .churn-console-lines {font-size:12px;max-height:46px;min-height:24px;}
}

/* A navegação e o conteúdo compartilham uma única estrutura em todas as larguras.
   O painel Cliente mantém a geometria da baseline até a revisão responsiva. */
.st-key-dashboard-workspace {
  grid-template-columns:minmax(0,1fr)!important;
  grid-template-rows:20px minmax(0,1fr)!important;
  min-height:0!important;
}
.st-key-dashboard-workspace > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-prediction-tabs),
.st-key-dashboard-prediction-tabs {
  width:100%!important;height:100%!important;min-height:0!important;overflow:hidden!important;
}
.st-key-dashboard-prediction-tabs [data-testid="stTabs"] {
  display:flex!important;flex-direction:column!important;min-height:0!important;
  height:100%!important;overflow:hidden!important;gap:0!important;
}
.st-key-dashboard-prediction-tabs [role="tablist"] {
  flex:0 0 auto!important;display:flex!important;gap:4px!important;
  overflow-x:auto!important;overflow-y:hidden!important;scrollbar-width:thin;
  min-height:40px!important;flex-wrap:nowrap!important;
}
.st-key-dashboard-prediction-tabs [role="tab"] {
  flex:0 0 auto!important;white-space:nowrap!important;
  padding:7px 12px!important;min-height:36px!important;
  font-size:14px!important;color:var(--n3-secondary)!important;
}
.st-key-dashboard-prediction-tabs [role="tab"][aria-selected="true"] {
  color:var(--n3-text)!important;font-weight:600!important;
}
.st-key-dashboard-prediction-tabs [role="tab"]:focus-visible {
  outline:2px solid var(--n3-text)!important;outline-offset:-3px!important;
}
.st-key-dashboard-prediction-tabs [role="tabpanel"] {
  flex:1 1 auto!important;min-height:0!important;min-width:0!important;
  overflow-y:auto!important;overflow-x:hidden!important;padding-top:12px!important;
  scrollbar-width:thin;scrollbar-color:var(--n3-outline) transparent;
}
.st-key-dashboard-prediction-tabs [role="tabpanel"] [data-testid="stVerticalBlock"] {min-width:0!important;}
.st-key-dashboard-prediction-panel {display:flex!important;flex-direction:column!important;gap:12px!important;min-width:0!important;}
.st-key-dashboard-analysis-section {height:auto!important;min-height:0!important;overflow:visible!important;}
.st-key-dashboard-analysis-section .churn-chart {height:173px;}
.st-key-dashboard-selection-section {display:grid!important;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,.9fr)!important;gap:12px!important;overflow:visible!important;align-items:stretch!important;}
.st-key-dashboard-selection-section > * {min-width:0!important;}
.st-key-dashboard-selection-section .churn-chromosome,.st-key-dashboard-selection-section .n3-impact {min-height:190px;}
.st-key-dashboard-selection-section .churn-chromosome .churn-bits {grid-template-columns:repeat(10,minmax(0,22px));}
@media(max-width:1150px) {
  .st-key-dashboard-selection-section {grid-template-columns:repeat(2,minmax(0,1fr))!important;}
  .st-key-dashboard-selection-section > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-monitor-section) {grid-column:1/-1;}
}
.st-key-dashboard-monitor-section {height:auto!important;min-height:0!important;overflow:visible!important;}
.st-key-dashboard-monitor-section .churn-console-lines {max-height:112px!important;}
.n3-terminal-log {background:#0A0B0D;border:1px solid var(--n3-line);border-radius:4px;padding:10px;font:13px/1.5 Consolas,"Liberation Mono",monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:55dvh;overflow:auto;user-select:text;}
.n3-workspace-link {color:var(--n3-text)!important;font-size:13px;text-decoration:underline;}
.n3-workspace-link:focus-visible {outline:2px solid var(--n3-text);outline-offset:2px;}
@media(max-width:1150px) {
  .st-key-dashboard-selection-section .churn-bits {grid-template-columns:repeat(10,minmax(0,1fr));}
}
@media(max-width:620px) {
  .st-key-dashboard-prediction-tabs [role="tablist"] {gap:0!important;min-height:36px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"] {padding:6px 7px!important;font-size:12px!important;}
  .st-key-dashboard-selection-section {grid-template-columns:minmax(0,1fr)!important;}
  .st-key-dashboard-analysis-section .churn-chart {height:180px;}
}
.st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.churn-panel-heading),
.st-key-dashboard-workspace > [data-testid="stLayoutWrapper"]:has(.churn-workspace-heading) {
  box-sizing:border-box!important;margin:0!important;padding:0!important;
  width:100%!important;min-width:0!important;
  height:20px!important;min-height:0!important;max-height:20px!important;
  align-self:start!important;overflow:visible!important;
}
.st-key-dashboard-client [data-testid="stElementContainer"]:has(.churn-panel-heading),
.st-key-dashboard-workspace [data-testid="stElementContainer"]:has(.churn-workspace-heading),
.st-key-dashboard-client [data-testid="stMarkdownContainer"]:has(.churn-panel-heading),
.st-key-dashboard-workspace [data-testid="stMarkdownContainer"]:has(.churn-workspace-heading) {
  box-sizing:border-box!important;margin:0!important;padding:0!important;
  height:20px!important;min-height:0!important;max-height:20px!important;
}
.churn-workspace-heading {
  position:relative;display:flex;align-items:center;justify-content:center;
  width:100%;height:20px;min-height:20px;margin:0;
}
.churn-comparison .churn-state {
  font-size:13px;margin:0 0 6px;text-align:right;color:var(--n3-muted);
}
.churn-comparison .churn-state.is-error {color:var(--n3-negative);}

/* Quatro abas locais, com rótulos completos mesmo em painéis estreitos. */
.st-key-dashboard-detail-tabs {min-width:0;}
.st-key-dashboard-detail-tabs [role="tablist"] {
  overflow-x:auto!important;overflow-y:hidden!important;
  flex-wrap:nowrap!important;scrollbar-width:thin;
  scrollbar-color:var(--n3-outline) transparent;
}
.st-key-dashboard-detail-tabs [role="tab"] {
  flex:0 0 auto!important;white-space:nowrap!important;
  padding:7px 7px!important;font-size:14px!important;
  color:var(--n3-secondary)!important;
}
.st-key-dashboard-detail-tabs [role="tab"][aria-selected="true"] {
  color:var(--n3-text)!important;font-weight:600!important;
}
/* React Aria usa box-shadow como anel de foco, criando duas barras laterais
   durante capturas. Foco de teclado permanece identificável pela faixa inferior. */
.st-key-dashboard-detail-tabs [role="tab"]:focus,
.st-key-dashboard-detail-tabs [role="tab"][data-focus-visible] {
  outline:none!important;box-shadow:none!important;
}
.st-key-dashboard-detail-tabs [role="tab"]:focus-visible,
.st-key-dashboard-detail-tabs [role="tab"][data-focus-visible] {
  background:var(--n3-elevated)!important;
  box-shadow:inset 0 -2px 0 var(--n3-outline)!important;
}
.st-key-dashboard-detail-tabs [role="tabpanel"] {
  min-width:0!important;padding-top:8px!important;
}

/* O campo de meses utiliza um componente v2 com valor e unidade protegida. */
/* Os quatro campos rápidos preenchem as mesmas duas colunas de largura.
   O componente v2 tem sua própria raiz, mas ocupa 100% do mesmo trilho. */
.st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
  min-width:0!important;
}
.st-key-dashboard-tenure-control {
  box-sizing:border-box!important;min-width:0!important;width:100%!important;
}
.st-key-dashboard-tenure-control [data-testid="stCustomComponentV2"] {
  box-sizing:border-box!important;min-width:0!important;width:100%!important;
}
@media(max-width:620px) {
  .st-key-dashboard-detail-tabs [role="tab"] {
    font-size:13px!important;padding:7px 8px!important;
  }
}

/* Reduz o espaço das abas no tablet para exibir também o último rótulo. */
@media (min-width:621px) and (max-width:900px) {
  .st-key-dashboard-detail-tabs [role="tablist"] {gap:0!important;}
  .st-key-dashboard-detail-tabs [role="tab"] {
    font-size:13px!important;padding:7px 3px!important;
  }
}
/* Quando o Cliente perde largura útil, as duas linhas rápidas passam a
   controles empilhados. Isso preserva os rótulos e os steppers nativos.
   A mesma regra serve a desktop estreito, tablet e janelas redimensionadas. */
@container n3-client (max-width:335px) {
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-tenure-control),
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(input[aria-label="Cobrança mensal"]) {
    display:flex!important;flex-direction:column!important;gap:7px!important;
  }
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-tenure-control) > [data-testid="stColumn"],
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(input[aria-label="Cobrança mensal"]) > [data-testid="stColumn"] {
    flex:0 0 auto!important;width:100%!important;min-width:0!important;
  }
}
/* Descrição do arquivo fica na dica; rótulo visível permanece em uma linha. */
.st-key-dashboard-monitor-section [data-testid="stDownloadButton"] button {
  white-space:nowrap!important;
}

/* I4: mesmas superfícies, conteúdo semântico e rolagem interna do log. */
.n3-metrics,.n3-methodology {display:flex;flex-direction:column;gap:12px;min-width:0;}
.n3-metrics-header,.n3-method-card,.n3-metrics-summary,.n3-metrics-table {
  background:var(--n3-control);border:1px solid var(--n3-line);border-radius:6px;padding:12px 16px;
}
.n3-metrics-header h3,.n3-methodology h3,.n3-method-card h4 {margin:0 0 6px;font-size:15px;font-weight:600;}
.n3-metrics-header p,.n3-method-card p,.n3-metrics-summary p {margin:4px 0;font-size:13px;line-height:1.5;color:var(--n3-secondary);}
.n3-metrics-table {width:100%;border-collapse:separate;border-spacing:0;table-layout:fixed;font-size:14px;overflow-wrap:anywhere;}
.n3-metrics-table th,.n3-metrics-table td {padding:9px 8px;border-bottom:1px solid var(--n3-line);text-align:left;height:40px;vertical-align:middle;}
.n3-metrics-table tr:last-child th,.n3-metrics-table tr:last-child td {border-bottom:0;}
.n3-metrics-table thead th {font-size:13px;color:var(--n3-secondary);}
.n3-metrics-table th:first-child {width:44%;}
.n3-metrics-table tbody th {font-weight:400;}
.n3-metrics-table td {font-variant-numeric:tabular-nums;font-weight:600;text-align:right;}
.n3-metrics-table thead th:not(:first-child) {text-align:right;}
.n3-metrics-section {margin:0 0 5px;font-size:15px;font-weight:600;}
.n3-metrics-note {font-size:12px;color:var(--n3-muted);margin:7px 0 0;line-height:1.4;}
.n3-method-stats {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;}
.n3-method-stats div {background:var(--n3-control);border:1px solid var(--n3-line);border-radius:6px;padding:10px 12px;min-width:0;}
.n3-method-stats strong {display:block;font-size:22px;font-variant-numeric:tabular-nums;}
.n3-method-stats span {font-size:12px;color:var(--n3-muted);}
.n3-method-grid {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}
.n3-formula {font-size:15px;color:var(--n3-text);font-weight:600;}
.n3-log-notice {font-size:12px;color:var(--n3-muted);margin:5px 0;}
.n3-terminal-log,.churn-console-lines {background:#0A0B0D;user-select:text;white-space:pre-wrap;overflow-wrap:anywhere;overflow-anchor:none;scroll-behavior:auto;}
.n3-terminal-log {height:clamp(150px,54dvh,650px);max-height:none;overflow:auto;scrollbar-width:thin;scrollbar-color:var(--n3-outline) transparent;}
.n3-terminal-log:focus-visible,.churn-console-lines:focus-visible {outline:2px solid #79A9F5;outline-offset:-2px;}
@media(max-width:620px) {
  .n3-method-stats,.n3-method-grid {grid-template-columns:repeat(2,minmax(0,1fr));}
  .n3-metrics-table {font-size:12px;padding:4px;}
  .n3-metrics-table th,.n3-metrics-table td {padding:7px 4px;}
  .n3-metrics-table thead th {font-size:11px;}
  .n3-method-card,.n3-metrics-header,.n3-metrics-summary {padding:10px;}
  .n3-terminal-log {height:180px;}
}
/* Contrato responsivo final: 12 px de margens e intervalo; Cliente
   de 366 px no desktop. Em telas empilhadas a página principal rola. */
@media(min-width:1024px) {
  .st-key-dashboard-workspace {padding:12px 15px!important;gap:10px!important;}
  .st-key-dashboard-prediction-panel {gap:10px!important;}
}
@media(min-width:1024px) and (max-width:1365px) {
  .st-key-dashboard-selection-section {grid-template-columns:repeat(2,minmax(0,1fr))!important;}
  .st-key-dashboard-selection-section > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-monitor-section) {grid-column:1/-1;}
}
@media(max-width:1023px) {
  .stApp {height:100dvh!important;overflow:hidden!important;}
  [data-testid="stMain"] {height:100dvh!important;overflow-y:auto!important;overflow-x:hidden!important;scrollbar-width:thin;}
  [data-testid="stMainBlockContainer"] {height:auto!important;min-height:100dvh!important;overflow:visible!important;}
  [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {gap:0!important;}
  /* A folha de estilo é injetada via Markdown e não ocupa uma linha visual. */
  [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :is([data-testid="stElementContainer"],[data-testid="stLayoutWrapper"]):has(style):not(:has(.st-key-dashboard-shell)) {display:none!important;}
  .st-key-dashboard-shell {height:auto!important;max-width:none!important;overflow:visible!important;}
  .st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) {
    position:static!important;grid-template-columns:minmax(0,1fr)!important;grid-template-rows:auto auto!important;
    width:100%!important;height:auto!important;max-height:none!important;gap:12px!important;
    margin:0!important;overflow:visible!important;
  }
  .st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"],
  .st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"],
  .st-key-dashboard-shell [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-client):has(.st-key-dashboard-workspace) > [data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] {
    height:auto!important;max-height:none!important;min-width:0!important;overflow:visible!important;
  }
  .st-key-dashboard-workspace {height:auto!important;max-height:none!important;grid-template-rows:20px auto!important;gap:10px!important;padding:12px 15px!important;overflow:visible!important;}
  .st-key-dashboard-workspace > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-prediction-tabs),
  .st-key-dashboard-prediction-tabs,
  .st-key-dashboard-prediction-tabs [data-testid="stTabs"] {height:auto!important;max-height:none!important;overflow:visible!important;}
  .st-key-dashboard-prediction-tabs [role="tabpanel"] {height:auto!important;max-height:none!important;overflow:visible!important;}
  .st-key-dashboard-prediction-panel {gap:10px!important;}
  .st-key-dashboard-prediction-tabs [role="tablist"] {gap:0!important;}
  .st-key-dashboard-prediction-tabs [role="tab"] {padding:6px 8px!important;font-size:13px!important;}
}
@media(min-width:700px) and (max-width:1023px) {
  .st-key-dashboard-client {height:auto!important;max-height:none!important;grid-template-rows:20px auto auto!important;}
  .st-key-dashboard-client > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-client-fields),
  .st-key-dashboard-client-fields {height:auto!important;max-height:none!important;overflow:visible!important;}
  .st-key-dashboard-client-fields {overflow-x:clip!important;overflow-y:visible!important;}
  .st-key-dashboard-selection-section {grid-template-columns:repeat(2,minmax(0,1fr))!important;}
}
@media(max-width:699px) {
  .st-key-dashboard-client {height:min(744px,calc(100dvh - 24px))!important;max-height:none!important;}
  .st-key-dashboard-selection-section {grid-template-columns:minmax(0,1fr)!important;}
  .st-key-dashboard-selection-section > [data-testid="stLayoutWrapper"]:has(.st-key-dashboard-monitor-section) {grid-column:auto;}
  .churn-comparison .churn-models {grid-template-columns:minmax(0,1fr);}
  .st-key-dashboard-prediction-tabs [role="tablist"] {justify-content:space-between!important;}
  .st-key-dashboard-prediction-tabs [role="tab"] {padding:6px 4px!important;font-size:12px!important;}
  .churn-panel-heading {font-size:16px!important;}
  .n3-method-grid {grid-template-columns:minmax(0,1fr);}
}
@media(max-width:389px) {
  .st-key-dashboard-workspace {padding:12px 7px!important;}
  .st-key-dashboard-client {padding:12px 11px!important;}
  .st-key-dashboard-client-fields,.st-key-dashboard-client-footer {padding-inline:2px!important;}
  .st-key-dashboard-detail-tabs [role="tab"] {padding:7px 4px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"] {padding:6px 2px!important;}
  .n3-metrics-table th:first-child {width:40%;}
}
@media(min-width:700px) and (max-width:1023px) {
  /* Calhas equivalentes em altura natural, sem recortar o rodapé. */
  .st-key-dashboard-client-fields {overflow-y:auto!important;}
}
/* Tooltips em camada independente: nunca recortar nos painéis roláveis. */
.n3-info-trigger {display:inline-grid;place-items:center;vertical-align:middle;width:24px;height:24px;margin-left:4px;padding:0;border:0;background:transparent;color:var(--n3-secondary);cursor:help;border-radius:4px;flex:none;}
.n3-info-trigger svg {width:18px;height:18px;}
.n3-info-trigger:hover {color:var(--n3-text);background:var(--n3-elevated);}
.n3-info-trigger:focus-visible,.churn-bit[data-n3-tip]:focus-visible {outline:2px solid #79A9F5;outline-offset:1px;}
.n3-tooltip {position:fixed;z-index:10000;box-sizing:border-box;width:220px;max-width:calc(100vw - 16px);max-height:calc(100dvh - 16px);overflow:auto;background:#202124;color:#D8D8D8;border:1px solid #383A3E;border-radius:5px;padding:7px 11px;font:12px/16px var(--n3-font-ui,"Segoe UI",sans-serif);box-shadow:0 4px 12px #0008;overflow-wrap:anywhere;user-select:text;}
.n3-tooltip[hidden] {display:none!important;}
/* I8.4 — insets Figma de 12 × 10 px, incluindo o contorno de 1 px. */
.n3-tooltip[data-kind="info"] {width:308px;padding:9px 11px;}
.n3-tooltip strong {display:block;color:#F5F5F5;font-size:13px;line-height:18px;font-weight:600;margin-bottom:2px;}
.n3-tooltip[data-kind="info"] strong {font-size:14px;margin-bottom:4px;}
.n3-tooltip[data-kind="info"][data-variant="summary"] {width:270px;}
.n3-tooltip p {font:inherit;margin:0;white-space:pre-line;}
.n3-tooltip[data-kind="info"] p + p {margin-top:16px;}
/* I8.5 — campos analíticos em linhas independentes, conforme 392:82632 / 392:82635. */
.n3-tooltip[data-kind="analytic"] .n3-tooltip-body {display:grid;gap:2px;}
.n3-tooltip[data-kind="analytic"] .n3-tip-label {font:400 12px/16px var(--n3-font-ui);color:#B7B7B7;}
.n3-tooltip[data-kind="analytic"] .n3-tip-value {font:500 13px/18px var(--n3-font-ui);color:#F5F5F5;font-variant-numeric:tabular-nums;}
@media(max-width:389px) {
  .n3-tooltip[data-kind="info"],.n3-tooltip[data-kind="info"][data-variant="summary"] {width:256px;}
}
.churn-bit:not([data-n3-tip]) {cursor:default;}
.churn-bit[data-n3-tip] {cursor:help;}
.n3-chart-hit {fill:transparent;pointer-events:all;}
.n3-chart-guide {stroke:#65686D;stroke-width:1;vector-effect:non-scaling-stroke;visibility:hidden;}
.n3-chart-point[data-n3-tip-open="true"] .n3-chart-guide,.n3-chart-point:focus-visible .n3-chart-guide {visibility:visible;}
.n3-chart-point[data-n3-tip-open="true"] .n3-chart-dot,.n3-chart-point:focus-visible .n3-chart-dot {stroke:#F5F5F5;stroke-width:2;vector-effect:non-scaling-stroke;}
@media(max-width:389px) {
  .churn-chromosome .churn-bit {height:29px;}
}
/* I5: tipografia local e geometria Carbon. */
.n3-info-trigger {width:24px;height:24px;}
.n3-info-trigger svg {width:14px;height:14px;}
.churn-chromosome .churn-bit {font-size:11px!important;line-height:16px!important;}
.churn-console-lines,.churn-console-lines * {font-size:11px!important;line-height:14px!important;}
.n3-terminal-log {font-size:13px!important;line-height:19px!important;}
.churn-chart .churn-section-top h3,.churn-chromosome .churn-section-top h3,.n3-impact .churn-section-top h3 {font-size:15px;}
.n3-chart-legend .n3-f1-key {background:repeating-linear-gradient(to right,#A6A9AE 0 5px,transparent 5px 8px);}
.st-key-dashboard-profile-actions [data-testid="stIconMaterial"] {font-size:0!important;background:currentColor;mask-size:contain;mask-repeat:no-repeat;mask-position:center;}
.st-key-dashboard-restore-action [data-testid="stIconMaterial"] {mask-image:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2032%2032%22%3E%3Cpath%20d%3D%22M20%2C10H7.8149l3.5874-3.5859L10%2C5%2C4%2C11%2C10%2C17l1.4023-1.4146L7.8179%2C12H20a6%2C6%2C0%2C0%2C1%2C0%2C12H12v2h8a8%2C8%2C0%2C0%2C0%2C0-16Z%22%2F%3E%3C%2Fsvg%3E");}
.st-key-dashboard-delete-action [data-testid="stIconMaterial"] {mask-image:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2032%2032%22%3E%3Crect%20x%3D%2212%22%20y%3D%2212%22%20width%3D%222%22%20height%3D%2212%22%2F%3E%3Crect%20x%3D%2218%22%20y%3D%2212%22%20width%3D%222%22%20height%3D%2212%22%2F%3E%3Cpath%20d%3D%22M4%2C6V8H6V28a2%2C2%2C0%2C0%2C0%2C2%2C2H24a2%2C2%2C0%2C0%2C0%2C2-2V8h2V6ZM8%2C28V8H24V28Z%22%2F%3E%3Crect%20x%3D%2212%22%20y%3D%222%22%20width%3D%228%22%20height%3D%222%22%2F%3E%3C%2Fsvg%3E");}
.st-key-dashboard-profile-choices .st-key-create_example button {position:relative!important;}
.st-key-dashboard-profile-choices .st-key-create_example button p {font-size:0!important;}
.st-key-dashboard-profile-choices .st-key-create_example button::after {content:"";position:absolute;width:24px;height:24px;background:currentColor;mask:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2032%2032%22%3E%3Cpolygon%20points%3D%2217%2C15%2017%2C8%2015%2C8%2015%2C15%208%2C15%208%2C17%2015%2C17%2015%2C24%2017%2C24%2017%2C17%2024%2C17%2024%2C15%20%22%2F%3E%3C%2Fsvg%3E") center/contain no-repeat;pointer-events:none;}
.st-key-dashboard-workspace [data-testid="stDownloadButton"] button {gap:6px!important;}
.st-key-dashboard-workspace [data-testid="stDownloadButton"] button::before {content:"";display:block;width:16px;height:16px;background:currentColor;mask:url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2032%2032%22%3E%3Cpath%20d%3D%22M26%2C24v4H6V24H4v4H4a2%2C2%2C0%2C0%2C0%2C2%2C2H26a2%2C2%2C0%2C0%2C0%2C2-2h0V24Z%22%2F%3E%20%3Cpolygon%20points%3D%2226%2014%2024.59%2012.59%2017%2020.17%2017%202%2015%202%2015%2020.17%207.41%2012.59%206%2014%2016%2024%2026%2014%22%2F%3E%3C%2Fsvg%3E") center/contain no-repeat;flex:none;}
@media(min-width:1366px) {
  .st-key-dashboard-selection-section .churn-chromosome,.st-key-dashboard-selection-section .n3-impact {min-height:210px;}
  .st-key-dashboard-monitor-section {min-height:210px!important;}
  .st-key-dashboard-monitor-section .churn-console-lines {max-height:132px!important;}
}
/* Auditoria de capturas: wrappers devem acompanhar a altura intrínseca dos
   cartões. Somente o painel de aba é rolável; nunca comprimir seus filhos. */
.st-key-dashboard-prediction-panel {height:auto!important;min-height:min-content!important;flex-shrink:0!important;gap:10px!important;}
.st-key-dashboard-prediction-panel > * {flex:0 0 auto!important;min-height:auto!important;height:auto!important;overflow:visible!important;}
.st-key-dashboard-prediction-panel > [data-testid="stLayoutWrapper"] > * {min-height:auto!important;}
.st-key-dashboard-prediction-panel [data-testid="stMarkdownContainer"]:has(.n3-status,.churn-comparison,.churn-chart,.churn-chromosome,.n3-impact) {margin:0!important;padding:0!important;}
.st-key-dashboard-selection-section {height:auto!important;min-height:min-content!important;overflow:visible!important;display:grid!important;}
.st-key-dashboard-selection-section > * {min-height:auto!important;height:auto!important;overflow:visible!important;}
.st-key-dashboard-prediction-panel .churn-section-top h3 {padding:0!important;margin:0!important;line-height:24px!important;}
.st-key-dashboard-prediction-panel .churn-section-top {min-height:24px;margin-bottom:8px;}
.st-key-dashboard-prediction-panel .churn-comparison {padding:0;border:0;}
.churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {padding:9px 14px;min-height:146px;}
.churn-model-name {line-height:24px;}
.churn-model-detail {font-size:12px;line-height:16px;}
.churn-prediction-value {line-height:36px;margin-top:2px;}
.churn-outcome {font-size:14px;line-height:18px;}
.n3-risk-track {height:8px;margin-top:6px;}
.n3-risk-scale {line-height:14px;margin-top:3px;}
.churn-chart-plot {min-height:0;flex:1 1 0;}
.churn-chart-plot-main {min-height:0;position:relative;padding-bottom:18px;}
.churn-chart-svg {height:100%;min-height:0;flex:1 1 0;}
.churn-chart-axis-y {position:relative;display:block;padding:0;margin:0 0 18px;flex:none;}
.churn-chart-axis-y span {position:absolute;right:0;line-height:14px;transform:translateY(-50%);}
.churn-chart-axis-x {position:absolute;left:0;right:0;bottom:0;height:14px;line-height:14px;margin:0;}
.churn-chart-axis-x span {position:absolute;transform:translateX(-50%);}
.churn-chart-axis-x span:first-child {transform:none;}
.churn-chart-axis-x span:last-child {transform:translateX(-100%);}
@media(min-width:1366px) {
  .st-key-dashboard-workspace {gap:0!important;}
  .st-key-dashboard-prediction-tabs [role="tabpanel"] {padding-top:6px!important;}
}
@media(max-width:699px) {
  .churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {padding:9px 12px;}
}
/* No tablet, os campos secundários também ocupam duas colunas.
   Um único formulário e as mesmas chaves em todas as resoluções. */
@media(min-width:700px) and (max-width:1023px) {
  .st-key-dashboard-detail-tabs [class*="st-key-dashboard-detail-fields-"] {
    display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;
    align-items:start!important;gap:10px 12px!important;
  }
  .st-key-dashboard-detail-tabs [class*="st-key-dashboard-detail-fields-"] > * {
    min-width:0!important;width:100%!important;
  }
  .st-key-dashboard-detail-tabs [class*="st-key-dashboard-detail-fields-"] > :has([data-testid="stCheckbox"]) {
    grid-column:1/-1;
  }
}
/* I7.1 — referência 4:2 (1366 × 768).
   Cliente: x=36..354; 32 px ações; labels regulares. O gutter
   bilateral continua reservado para preservar o alinhamento ao rolar. */
@media(min-width:1024px) {
  .st-key-dashboard-client {--n3-client-content-inset:1px;}
  /* Transferir 5 px do espaço entre o rótulo e os círculos para depois
     da linha dos perfis. Os campos principais permanecem em y=161. */
  .st-key-dashboard-profile-picker {padding-bottom:5px!important;}
  .st-key-dashboard-profile-picker .churn-profile-label {margin-bottom:1px;}
  .st-key-dashboard-profile-choices,.st-key-dashboard-profile-actions {
    height:var(--n3-profile-button-size)!important;
    min-height:var(--n3-profile-button-size)!important;
  }
  .st-key-dashboard-client [data-testid="stSelectbox"] input[role="combobox"],
  .st-key-dashboard-client [data-testid="stNumberInput"] input {font-weight:400!important;}
}
@media(min-width:1366px) {
  .st-key-dashboard-prediction-tabs [role="tablist"] {
    min-height:34px!important;height:34px!important;
    align-items:flex-end!important;gap:41px!important;
    border-bottom:0!important;box-shadow:none!important;
  }
  .st-key-dashboard-prediction-tabs [role="tab"] {
    min-height:24px!important;height:24px!important;
    padding:0 0 5px!important;font-size:14px!important;line-height:18px!important;
    font-weight:400!important;
  }
  .st-key-dashboard-prediction-tabs [role="tab"][aria-selected="true"] {font-weight:600!important;}
  .st-key-dashboard-prediction-tabs [role="tabpanel"] {padding-top:16px!important;}
  .st-key-dashboard-detail-tabs [role="tablist"] {
    justify-content:flex-start!important;gap:0!important;
    border-bottom:0!important;box-shadow:none!important;
  }
  .st-key-dashboard-detail-tabs [role="tab"] {
    padding:0!important;min-width:0!important;font-weight:400!important;
  }
  .st-key-dashboard-detail-tabs [role="tab"][aria-selected="true"] {font-weight:600!important;}
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(1) {margin-right:43px!important;}
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(2) {margin-right:41px!important;}
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(3) {margin-right:47px!important;}
  .st-key-dashboard-detail-tabs [role="tabpanel"] {padding-top:16px!important;}
}
/* A linha de fundo do React Aria é um pseudo-elemento, não uma borda.
   Preservar o indicador ativo e o foco; remover somente a linha contínua. */
:is(.st-key-dashboard-detail-tabs,.st-key-dashboard-prediction-tabs) [role="tablist"]::after {background:transparent!important;}
:is(.st-key-dashboard-detail-tabs,.st-key-dashboard-prediction-tabs) [role="tab"] p {
  font-size:inherit!important;line-height:18px!important;font-weight:400!important;
}
:is(.st-key-dashboard-detail-tabs,.st-key-dashboard-prediction-tabs) [role="tab"][aria-selected="true"] p {font-weight:600!important;}
/* I7.3 — cards de resultado, referência 4:2 / 5:182 e variantes
   compactas 334:10692 / 334:10945 / 334:11198 / 364:54826.
   Coordenadas relativas ao cartão; o tooltip permanece no portal. */
.churn-comparison .churn-models {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;}
.churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {
  position:relative;box-sizing:border-box;min-width:0;height:146px;min-height:146px;
  background:var(--n3-surface);border:1px solid var(--n3-surface-alt);
  border-radius:6px;padding:0 19px;
  --n3-model-inset:19px;--n3-model-track-top:98px;
}
.churn-comparison .churn-model-name {
  position:absolute;left:var(--n3-model-inset);right:var(--n3-model-inset);top:12px;
  height:24px;display:flex;justify-content:space-between;align-items:center;
  font-size:15px;line-height:20px;font-weight:600;color:var(--n3-text);
}
.churn-comparison .n3-info-trigger {margin-left:0;margin-right:-3px;color:var(--n3-muted);}
.churn-comparison .churn-prediction-value {
  position:absolute;right:var(--n3-model-inset);top:34px;height:58px;
  display:flex;align-items:center;justify-content:flex-end;
  margin:0;font-size:36px;line-height:44px;font-weight:600;letter-spacing:0;
  white-space:nowrap;color:var(--n3-text);
}
.churn-comparison .churn-prediction-value.is-negative {color:var(--n3-negative);}
.churn-comparison .churn-prediction-value.is-positive {color:var(--n3-positive);}
.churn-comparison .churn-prediction-value.is-unavailable {font-size:24px;line-height:30px;color:var(--n3-secondary);}
.churn-comparison .churn-prediction-value.is-unavailable:not(.is-empty) {font-size:18px;}
.churn-comparison .n3-prob-suffix {font-size:24px;line-height:30px;color:var(--n3-muted);align-self:center;transform:translateY(4px);}
.churn-comparison .churn-outcome {
  position:absolute;left:var(--n3-model-inset);bottom:54px;
  font-size:13px;line-height:20px;font-weight:400;color:var(--n3-muted);white-space:nowrap;
}
.churn-comparison .n3-risk-track {
  position:absolute;left:var(--n3-model-inset);right:var(--n3-model-inset);top:var(--n3-model-track-top);
  height:11px;margin:0;border-radius:6px;
  background:linear-gradient(to right,#222A25 0 50%,#2C2324 50% 100%);
}
.churn-comparison .n3-risk-fill {position:absolute;left:0;top:2px;height:7px;border-radius:4px;}
.churn-comparison .n3-risk-threshold {left:50%;top:-4px;bottom:auto;width:2px;height:19px;transform:translateX(-50%);background:var(--n3-text);}
.churn-comparison .n3-risk-scale {
  position:absolute;left:var(--n3-model-inset);right:var(--n3-model-inset);
  top:calc(var(--n3-model-track-top) + 19px);height:18px;
  margin:0;font-size:12px;line-height:18px;font-weight:400;
  display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
}
.churn-comparison .n3-risk-scale span:nth-child(2) {text-align:center;}
.churn-comparison .n3-risk-scale span:last-child {text-align:right;}
@media(max-width:1365px) {
  .churn-comparison .churn-model,.churn-comparison .churn-model+.churn-model {
    height:158px;min-height:158px;padding:0 20px;
    --n3-model-inset:20px;--n3-model-track-top:111px;
  }
  .churn-comparison .churn-model-name {top:13px;}
  .churn-comparison .churn-prediction-value {top:35px;height:50px;}
  .churn-comparison .churn-outcome {bottom:auto;top:85px;}
}
@media(min-width:1024px) and (max-width:1365px), (max-width:699px) {
  .churn-comparison .churn-models {grid-template-columns:minmax(0,1fr);gap:10px;}
}
/* I7.1 — reauditoria das variantes 1024, 768, 390 e 320.
   As mesmas entradas e chaves continuam montadas; mudar somente o layout. */
.st-key-dashboard-client {
  --n3-client-content-inset:1px;--n3-profile-button-size:32px;--n3-profile-button-gap:4px;
}
.st-key-dashboard-profile-picker {padding-bottom:5px!important;}
.st-key-dashboard-profile-picker .churn-profile-label {margin-bottom:1px;}
.st-key-dashboard-profile-choices,.st-key-dashboard-profile-actions {
  height:var(--n3-profile-button-size)!important;min-height:var(--n3-profile-button-size)!important;
}
.st-key-dashboard-workspace {gap:0!important;}
.st-key-dashboard-prediction-tabs [role="tablist"] {
  min-height:34px!important;height:34px!important;align-items:flex-end!important;
  gap:0!important;border-bottom:0!important;box-shadow:none!important;
}
.st-key-dashboard-prediction-tabs [role="tab"] {
  min-height:24px!important;height:24px!important;padding:0 0 5px!important;
  font-size:14px!important;line-height:18px!important;font-weight:400!important;
}
.st-key-dashboard-prediction-tabs [role="tab"][aria-selected="true"] {font-weight:600!important;}
.st-key-dashboard-prediction-tabs [role="tabpanel"] {padding-top:16px!important;}
@media(min-width:700px) {
  .st-key-dashboard-prediction-tabs [role="tablist"] {justify-content:flex-start!important;}
  .st-key-dashboard-prediction-tabs [role="tab"]:nth-child(1) {width:39px;margin-right:41px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"]:nth-child(2) {width:53px;margin-right:38px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"]:nth-child(3) {width:53px;margin-right:38px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"]:nth-child(4) {width:75px;}
}
.st-key-dashboard-detail-tabs [role="tablist"] {
  justify-content:flex-start!important;gap:0!important;
  border-bottom:0!important;box-shadow:none!important;
}
.st-key-dashboard-detail-tabs [role="tab"] {
  padding:0!important;min-width:0!important;font-size:14px!important;font-weight:400!important;
}
.st-key-dashboard-detail-tabs [role="tab"][aria-selected="true"] {font-weight:600!important;}
.st-key-dashboard-detail-tabs [role="tabpanel"] {padding-top:16px!important;}
@media(min-width:390px) and (max-width:699px), (min-width:1024px) {
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(1) {margin-right:43px!important;}
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(2) {margin-right:41px!important;}
  .st-key-dashboard-detail-tabs [role="tab"]:nth-child(3) {margin-right:47px!important;}
}
@media(min-width:700px) and (max-width:1023px) {
  .st-key-dashboard-detail-tabs [role="tablist"] {justify-content:space-between!important;padding-right:30px!important;}
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"] {
    display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:16px!important;
  }
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    width:100%!important;min-width:0!important;max-width:none!important;
  }
  .st-key-dashboard-detail-tabs [class*="st-key-dashboard-detail-fields-"] {column-gap:16px!important;}
  .st-key-dashboard-client-footer {padding-top:33px!important;}
}
@media(max-width:699px) {
  .st-key-dashboard-prediction-tabs [role="tablist"] {justify-content:space-between!important;}
}
@media(max-width:389px) {
  /* O Figma estreito reserva 12 px de cada lado do painel de 296 px.
     A rolagem continua nativa; a calha visível não consome largura. */
  .st-key-dashboard-client-fields,.st-key-dashboard-client-footer {
    padding-inline:0!important;scrollbar-width:none!important;
  }
  .st-key-dashboard-quick-fields {
    display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;
    gap:10px 16px!important;align-items:start!important;
  }
  .st-key-dashboard-quick-fields > [data-testid="stLayoutWrapper"],
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(.st-key-dashboard-tenure-control),
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"]:has(input[aria-label="Cobrança mensal"]) {
    display:contents!important;
  }
  .st-key-dashboard-quick-fields [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    width:100%!important;max-width:none!important;min-width:0!important;
  }
  .st-key-dashboard-quick-fields [data-testid="stColumn"]:has(.st-key-dashboard-tenure-control),
  .st-key-dashboard-quick-fields [data-testid="stColumn"]:has(input[aria-label="Cobrança mensal"]) {grid-column:1/-1;}
  .st-key-dashboard-detail-tabs [role="tablist"] {justify-content:space-between!important;padding-right:30px!important;}
  .st-key-dashboard-prediction-tabs [role="tab"] {font-size:13px!important;}
}
/* Na composição compacta o separador é horizontal, como em 333:10197. */
@media(max-width:1365px) {
  .n3-status-progress::before,.n3-status-stat::before {display:none;}
}
/* I7.4: gráfico 4:2 / 5:182 e variantes compactas.
   Área de desenho de 124 px, com 3 níveis e 4 guias verticais (I8.2). */
.st-key-dashboard-analysis-section .churn-chart {
  box-sizing:border-box;position:relative;height:173px;min-height:173px;
  background:var(--n3-surface);border:1px solid var(--n3-surface-alt);
  border-radius:6px;padding:0;display:block;
  --n3-chart-inset:13px;--n3-chart-right:19px;--n3-chart-top:37px;
}
.st-key-dashboard-analysis-section .churn-chart .churn-section-top {
  position:absolute;top:10px;left:19px;right:19px;
  height:20px;min-height:20px;margin:0;
  display:flex;align-items:center;justify-content:space-between;flex-wrap:nowrap;gap:12px;
}
.st-key-dashboard-analysis-section .churn-chart .churn-section-top h3 {
  font-size:15px!important;font-weight:600;line-height:20px!important;min-width:0;
}
.n3-chart-legend {display:flex;align-items:center;gap:24px;flex:none;font-size:13px;line-height:17px;font-weight:400;color:var(--n3-muted);}
.n3-chart-legend span {gap:8px;white-space:nowrap;}
.n3-chart-legend i {width:24px;height:2px;}
.st-key-dashboard-analysis-section .churn-chart-plot {
  position:absolute;top:var(--n3-chart-top);left:var(--n3-chart-inset);right:var(--n3-chart-right);
  height:124px;display:flex;gap:3px;
}
.churn-chart-axis-y {
  position:relative;width:33px;flex:0 0 33px;height:86.2px;
  margin:8.9px 0 0;padding:0;display:block;
  font-size:12px;line-height:15px;color:var(--n3-muted);
}
.churn-chart-axis-y span {left:0;right:auto;line-height:15px;}
.churn-chart-plot-main {position:relative;min-width:0;flex:1;height:124px;padding:0;}
.churn-chart-svg {position:absolute;left:0;top:8.9px;width:100%;height:86.2px;min-height:0;overflow:visible;}
.churn-chart-grid line {stroke:var(--n3-line);stroke-width:1;opacity:.45;vector-effect:non-scaling-stroke;}
.churn-chart-line {stroke-width:2;}
.churn-chart-line.n3-f1-line {stroke-width:2;stroke-dasharray:5 4;}
.churn-chart-axis-x {
  top:109px;bottom:auto;left:0;right:0;height:15px;margin:0;
  font-size:12px;line-height:15px;color:var(--n3-secondary);
}
.churn-chart-axis-x span:first-child,.churn-chart-axis-x span:last-child {transform:translateX(-50%);}
.n3-chart-point circle {visibility:hidden;}
.n3-chart-point[data-n3-tip-open="true"] circle,.n3-chart-point:focus-visible circle {visibility:visible;}
@media(max-width:1365px) {
  .st-key-dashboard-analysis-section .churn-chart {
    height:196px;min-height:196px;--n3-chart-inset:14px;--n3-chart-right:20px;--n3-chart-top:61px;
  }
  .st-key-dashboard-analysis-section .churn-chart .churn-section-top {
    top:11px;left:20px;right:20px;height:43px;min-height:43px;
    flex-direction:column;align-items:flex-start;justify-content:flex-start;gap:6px;
  }
}
/* I7.5 — cromossomo, frames 4:2, 5:182 e respectivas variantes.
   Cartões inferiores compartilham os trilhos originais do resumo. */
.st-key-dashboard-selection-section {
  grid-template-columns:minmax(0,31fr) minmax(0,31fr) minmax(0,28fr)!important;
  gap:16px!important;
}
@media(min-width:700px) and (max-width:1023px) {
  .st-key-dashboard-selection-section {grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:10px 16px!important;}
}
@media(min-width:1024px) and (max-width:1365px), (max-width:699px) {
  .st-key-dashboard-selection-section {grid-template-columns:minmax(0,1fr)!important;gap:10px!important;}
}
.st-key-dashboard-selection-section .churn-chromosome {
  position:relative;box-sizing:border-box;height:210px;min-height:210px;
  background:var(--n3-surface);border:1px solid var(--n3-surface-alt);border-radius:6px;
  padding:0;
}
.st-key-dashboard-selection-section .churn-chromosome .churn-section-top {
  position:absolute;top:14px;left:19px;right:19px;
  display:flex;align-items:center;justify-content:space-between;flex-wrap:nowrap;
  gap:4px;height:24px;min-height:24px;margin:0;
}
.st-key-dashboard-selection-section .churn-chromosome .churn-section-top h3 {
  font-size:15px!important;font-weight:600;line-height:20px!important;
  white-space:nowrap;min-width:0;
}
.churn-chromosome .n3-info-trigger {margin-left:0;margin-right:-3px;color:var(--n3-muted);}
.st-key-dashboard-selection-section .churn-chromosome .churn-bits {
  position:absolute;top:69px;left:19px;right:19px;
  display:flex;flex-direction:column;align-items:center;gap:9px;
}
.churn-gene-row {
  display:flex;justify-content:center;gap:2.222222px;
  width:min(270px,100%);height:29px;min-width:0;
}
.st-key-dashboard-selection-section .churn-chromosome .churn-bit {
  box-sizing:border-box;flex:0 0 calc((100% - 20px)/10);min-width:0;
  height:29px;display:flex;align-items:center;justify-content:center;
  background:var(--n3-control);border:1px solid var(--n3-line);border-radius:3px;
  font-size:12px!important;line-height:16px!important;color:var(--n3-muted);
}
.st-key-dashboard-selection-section .churn-chromosome .churn-bit.is-on {
  background:var(--n3-text);border-color:var(--n3-text);color:#000;
}
.st-key-dashboard-selection-section .churn-chromosome .churn-bit.is-unavailable {
  opacity:.5;cursor:default;
}
.churn-chromosome-note {
  position:absolute;top:169px;left:19px;right:19px;
  display:flex;align-items:center;gap:18px;margin:0;
  font-size:12px;line-height:16px;font-weight:400;color:var(--n3-muted);
}
.churn-gene-key {display:inline-flex;align-items:center;gap:7px;white-space:nowrap;}
.churn-gene-sample {
  box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;
  flex:0 0 20px;width:20px;height:20px;
  background:var(--n3-control);border:1px solid var(--n3-line);border-radius:3px;
  font:400 11px/16px "IBM Plex Mono",Consolas,monospace;color:var(--n3-muted);
}
.churn-gene-sample.is-on {background:var(--n3-text);border-color:var(--n3-text);color:#000;}
@media(max-width:389px) {
  .churn-gene-row {width:min(238px,100%);gap:2px;}
  .st-key-dashboard-selection-section .churn-chromosome .churn-bit {flex-basis:calc((100% - 18px)/10);}
  .churn-chromosome-note {gap:clamp(4px,4vw,18px);}
}
/* I7.6 — Impacto da seleção (4:2, 5:182 e variantes compactas).
   Valores acima dos rótulos; diferenças mantidas na escala original. */
.st-key-dashboard-selection-section .n3-impact {
  position:relative;box-sizing:border-box;height:210px;min-height:210px;
  background:var(--n3-surface);border:1px solid var(--n3-surface-alt);
  border-radius:6px;padding:0;
}
.st-key-dashboard-selection-section .n3-impact .churn-section-top {
  position:absolute;top:14px;left:19px;right:19px;
  display:flex;align-items:center;justify-content:space-between;flex-wrap:nowrap;
  gap:4px;height:24px;min-height:24px;margin:0;
}
.st-key-dashboard-selection-section .n3-impact .churn-section-top h3 {
  font-size:15px!important;line-height:20px!important;font-weight:600;min-width:0;
}
.n3-impact .n3-info-trigger {margin-left:0;margin-right:-3px;color:var(--n3-muted);}
.n3-impact .churn-metrics {
  position:absolute;top:76.5px;left:19px;right:19px;height:65px;
  grid-template-columns:repeat(3,minmax(0,1fr));gap:0;margin:0;
}
.n3-impact .churn-metric {
  display:grid;grid-template-rows:24px 11px 30px;min-width:0;text-align:center;
}
.n3-impact .churn-metric dd {
  grid-row:1;grid-column:1;margin:0;font-size:20px;font-weight:600;line-height:24px;
  white-space:nowrap;color:var(--n3-text);
}
.n3-impact .churn-metric dt {
  grid-row:3;grid-column:1;font-size:12px;line-height:15px;font-weight:400;
  color:var(--n3-secondary);white-space:normal;
}
.n3-impact .n3-impact-divider {
  position:absolute;top:150px;left:19px;right:19px;height:1px;background:var(--n3-surface-alt);
}
.n3-impact .n3-workspace-link {
  position:absolute;top:160px;left:19px;right:19px;height:29px;
  box-sizing:border-box;display:flex;align-items:center;justify-content:space-between;
  margin:0;padding:0;border:0;font-size:13px;line-height:18px;font-weight:500;
  color:var(--n3-muted)!important;text-decoration:none;gap:8px;
}
.n3-impact .n3-workspace-link svg {
  flex:0 0 16px;width:16px;height:16px;transform:rotate(-90deg);
}
.n3-impact .n3-workspace-link:hover {color:var(--n3-text)!important;text-decoration:underline;}
/* I8.3 — notas históricas independentes, de menor hierarquia. */
.n3-history-note {
  display:block;box-sizing:border-box;
  font:400 12px/16px var(--n3-font-ui);color:var(--n3-muted);
  white-space:nowrap;text-align:right;
}
.churn-chromosome > .n3-history-note,.n3-impact > .n3-history-note {
  position:absolute;top:42px;right:19px;
}
.n3-chart-history-note {margin-left:auto;flex:none;}
.n3-history-short {display:none;}
@media(max-width:1365px) {
  .churn-chart .n3-chart-history-note {position:absolute;top:2px;right:0;margin:0;}
  .n3-history-full {display:none;}
  .n3-history-short {display:inline;}
}
@media(min-width:1366px) and (min-height:700px) and (max-height:767px) {
  .churn-chromosome > .n3-history-note,.n3-impact > .n3-history-note {top:39px;}
}
/* I7.7 — Monitor, frames 4:2 / 5:63 / 5:182 e variantes.
   Cabeçalho de 32 px, console de 132 px; rolagem exclusivamente interna. */
.st-key-dashboard-selection-section .st-key-dashboard-monitor-section {
  box-sizing:border-box;position:relative;height:210px!important;min-height:210px!important;
  max-height:210px!important;overflow:visible!important;background:var(--n3-surface);
  border:1px solid var(--n3-surface-alt);border-radius:6px;padding:10px 19px 19px!important;
  display:flex!important;flex-direction:column!important;gap:15px!important;
}
.st-key-dashboard-monitor-section > [data-testid="stLayoutWrapper"] {
  flex:0 0 auto!important;min-height:0!important;min-width:0!important;
}
.st-key-dashboard-monitor-header {
  display:grid!important;grid-template-columns:minmax(0,1fr) 32px!important;
  grid-template-rows:32px!important;grid-auto-rows:32px!important;
  gap:8px!important;align-items:start!important;height:32px!important;min-height:32px!important;
}
.st-key-dashboard-monitor-header > * {min-width:0!important;}
/* O wrapper do download com tooltip pode ter altura intrínseca maior.
   A linha explícita mantém a caixa do título centrada em 32 px. */
.st-key-dashboard-monitor-header > [data-testid="stElementContainer"]:has(.churn-monitor-title) {
  display:flex!important;align-items:center!important;height:32px!important;
  min-height:32px!important;margin:0!important;padding:0!important;
}
.st-key-dashboard-monitor-header [data-testid="stMarkdown"]:has(.churn-monitor-title),
.st-key-dashboard-monitor-header [data-testid="stMarkdownContainer"]:has(.churn-monitor-title) {
  margin:0!important;padding:0!important;
}
.st-key-dashboard-monitor-header .churn-monitor-title {
  font-size:15px;font-weight:600;line-height:20px;margin:0;padding:0;
}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button {
  box-sizing:border-box!important;position:relative!important;display:flex!important;
  align-items:center!important;justify-content:center!important;
  width:32px!important;min-width:32px!important;height:32px!important;min-height:32px!important;
  padding:0!important;gap:0!important;background:var(--n3-surface)!important;
  border:1px solid var(--n3-outline)!important;border-radius:4px!important;
  color:var(--n3-secondary)!important;
}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button p {
  position:absolute!important;width:1px!important;height:1px!important;
  overflow:hidden!important;clip-path:inset(50%)!important;white-space:nowrap!important;
}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button::before {width:20px!important;height:20px!important;}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button:disabled {
  color:var(--n3-outline)!important;opacity:.65!important;cursor:default!important;
}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button:not(:disabled):hover {
  background:var(--n3-elevated)!important;color:var(--n3-text)!important;
}
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button:focus-visible {
  outline:2px solid #79A9F5!important;outline-offset:2px!important;
}
.st-key-dashboard-monitor-section .churn-console {
  height:132px;box-sizing:border-box;margin:0;border:0;border-radius:4px;background:var(--n3-control);
}
.st-key-dashboard-monitor-section .churn-console-lines {
  box-sizing:border-box;height:132px!important;min-height:132px!important;max-height:132px!important;
  margin:0;padding:9px 10px;overflow:auto;overflow-x:hidden;border-radius:4px;
  background:var(--n3-control);font-size:11px!important;line-height:14px!important;
  color:var(--n3-secondary);scrollbar-width:thin;
}
.st-key-dashboard-monitor-section .churn-log-line {
  display:block;margin:0 0 7px;white-space:pre-wrap;overflow-wrap:anywhere;font-weight:400!important;
}
.st-key-dashboard-monitor-section .churn-log-line:last-child {margin-bottom:0;}
.st-key-dashboard-monitor-section .churn-log-line.is-result,
.st-key-dashboard-monitor-section .churn-log-line.is-step {color:var(--n3-text);}
.st-key-dashboard-monitor-section .n3-monitor-notice {
  display:block;color:var(--n3-muted);margin:0 0 7px;white-space:pre-wrap;
}
.st-key-dashboard-monitor-section .n3-monitor-notice:last-child {margin-bottom:0;}
/* I7.8 — Terminal: 346:30000/02/04/06/08/10 e variantes compactas. */
.st-key-dashboard-terminal-section {
  --n3-terminal-height:613px;
  min-width:0!important;gap:12px!important;
}
.st-key-dashboard-terminal-card {
  box-sizing:border-box!important;height:var(--n3-terminal-height)!important;
  min-height:var(--n3-terminal-height)!important;
  background:#0A0B0D;border:1px solid var(--n3-line);border-radius:6px;
  display:flex!important;flex-direction:column!important;gap:0!important;
  padding:0!important;overflow:hidden!important;
}
.st-key-dashboard-terminal-card > * {flex:0 0 auto!important;min-width:0!important;}
.st-key-dashboard-terminal-header {
  box-sizing:border-box!important;display:grid!important;
  grid-template-columns:minmax(0,1fr) 32px!important;grid-template-rows:47px!important;
  height:48px!important;min-height:48px!important;
  border-bottom:1px solid var(--n3-line);padding:0 19px!important;
  gap:8px!important;align-items:start!important;
}
.st-key-dashboard-terminal-header > * {min-width:0!important;}
.st-key-dashboard-terminal-header > [data-testid="stElementContainer"]:has(.n3-terminal-heading) {
  display:flex!important;align-items:center!important;height:47px!important;min-height:47px!important;
}
.n3-terminal-heading {display:flex;align-items:center;gap:12px;white-space:nowrap;}
.n3-terminal-title {font-size:15px;line-height:20px;font-weight:600;color:var(--n3-secondary);}
.n3-terminal-readonly {font-size:12px;line-height:16px;font-weight:400;color:var(--n3-muted);}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button {
  box-sizing:border-box!important;position:relative!important;display:flex!important;
  width:32px!important;min-width:32px!important;height:32px!important;min-height:32px!important;
  align-items:center!important;justify-content:center!important;padding:0!important;gap:0!important;
  margin-top:7px!important;background:var(--n3-surface)!important;
  color:var(--n3-secondary)!important;border:1px solid var(--n3-control-outline)!important;border-radius:4px!important;
}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button p {
  position:absolute!important;width:1px!important;height:1px!important;overflow:hidden!important;
  clip-path:inset(50%)!important;white-space:nowrap!important;
}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button::before {width:20px!important;height:20px!important;}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button:disabled {color:var(--n3-outline)!important;opacity:.65!important;}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button:not(:disabled):hover {background:var(--n3-elevated)!important;color:var(--n3-text)!important;}
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button:focus-visible {outline:2px solid #79A9F5!important;outline-offset:2px!important;}
.st-key-dashboard-terminal-section [data-testid="stMarkdownContainer"] {margin:0!important;padding:0!important;}
.n3-terminal-flow {
  position:relative;box-sizing:border-box;height:calc(var(--n3-terminal-height) - 50px);
}
.st-key-dashboard-terminal-section .n3-terminal-log {
  box-sizing:border-box;height:100%;min-height:0;max-height:none;border:0;border-radius:0;
  padding:12px 19px;white-space:normal;overflow-y:auto;overflow-x:hidden;
  color:var(--n3-secondary);background:#0A0B0D;
}
.stApp .n3-terminal-event {font-family:"Cascadia Mono",Consolas,"Liberation Mono",monospace!important;
  font-size:13px!important;line-height:19px!important;font-weight:400!important;
  display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 3px;}
.n3-terminal-event:last-child {margin-bottom:0;}
.n3-terminal-event.is-emphasis {color:var(--n3-text);}
.n3-terminal-event.is-detail {color:var(--n3-muted);}
.n3-terminal-event.is-error {color:#E94B75;}
.stApp .n3-terminal-empty {position:absolute;left:19px;right:19px;top:12px;pointer-events:none;
  font:400 13px/19px "Cascadia Mono",Consolas,monospace!important;color:var(--n3-muted);}
.n3-terminal-footer {display:flex;justify-content:space-between;align-items:flex-start;gap:14px;
  color:var(--n3-muted);font-size:13px;line-height:18px;}
.n3-terminal-format {font-size:12px;line-height:18px;white-space:nowrap;}
@media(min-width:1024px) and (max-width:1365px) {
  .st-key-dashboard-terminal-section {--n3-terminal-height:593px;}
}
@media(min-width:700px) and (max-width:1023px) {
  .st-key-dashboard-terminal-section {--n3-terminal-height:540px;}
}
@media(max-width:699px) {
  .st-key-dashboard-terminal-section {--n3-terminal-height:420px;}
}
@media(max-width:1365px) {
  .n3-terminal-footer {flex-direction:column;gap:4px;}
}
@media(max-width:389px) {
  .st-key-dashboard-terminal-header {padding-right:3px!important;}
  .n3-terminal-heading {gap:8px;}
}
@media(min-width:1024px) and (max-height:767px) {
  .st-key-dashboard-terminal-section {--n3-terminal-height:clamp(250px,calc(100dvh - 175px),613px);}
}
/* I7.8-R: viewport útil do notebook, independente da resolução física.
   Centralizar a máscara Carbon na caixa do botão, sem depender da largura
   intrínseca dos wrappers de texto/tooltip gerados pelo Streamlit. */
.st-key-dashboard-monitor-header [data-testid="stDownloadButton"] button::before,
.st-key-dashboard-terminal-header [data-testid="stDownloadButton"] button::before {
  position:absolute!important;left:50%!important;top:50%!important;
  transform:translate(-50%,-50%)!important;margin:0!important;
  width:20px!important;height:20px!important;pointer-events:none;
}
/* Preservar a composição de referência de 768 px e os controles de 42 px.
   Reduzir apenas espaços verticais em desktops com HUD/barras do navegador. */
@media (min-width:1024px) and (min-height:700px) and (max-height:767px) {
  .st-key-dashboard-client {
    --n3-client-fit-cut:clamp(0px,calc((768px - 100dvh)*.12),5px);
    row-gap:calc(12px - var(--n3-client-fit-cut)*.5)!important;
  }
  .st-key-dashboard-client-fields,
  .st-key-dashboard-quick-fields,
  .st-key-dashboard-detail-tabs [class*="st-key-dashboard-detail-fields-"] {
    row-gap:calc(10px - var(--n3-client-fit-cut))!important;
  }
  .st-key-dashboard-client [data-testid="stWidgetLabel"] {
    margin-bottom:calc(6px - var(--n3-client-fit-cut)*.4)!important;
  }
  .st-key-dashboard-detail-tabs [role="tabpanel"] {
    padding-top:calc(16px - var(--n3-client-fit-cut))!important;
  }
  .st-key-dashboard-client-footer {
    padding-top:calc(8px - var(--n3-client-fit-cut)*.5)!important;
  }
}
/* Painel em três colunas: absorver o déficit de altura sem zoom global.
   O eixo Y conserva três rótulos e os genes/ações mantêm suas dimensões.
   Abaixo de 700 px, ou em desktop compacto, permanece rolagem nativa. */
@media (min-width:1366px) and (min-height:700px) and (max-height:767px) {
  .st-key-dashboard-prediction-panel {
    --n3-fit-deficit:calc(770px - 100dvh);
    --n3-fit-chart-cut:min(26px,calc(var(--n3-fit-deficit)*.52));
    --n3-fit-bottom-cut:min(26px,calc(var(--n3-fit-deficit)*.48));
    --n3-fit-gap-cut:clamp(0px,calc((var(--n3-fit-deficit) - var(--n3-fit-chart-cut) - var(--n3-fit-bottom-cut))/3),6px);
    gap:calc(10px - var(--n3-fit-gap-cut))!important;
  }
  .st-key-dashboard-analysis-section .churn-chart {
    height:calc(173px - var(--n3-fit-chart-cut));min-height:calc(173px - var(--n3-fit-chart-cut));
  }
  .st-key-dashboard-analysis-section .churn-chart-plot,
  .churn-chart-plot-main {height:calc(124px - var(--n3-fit-chart-cut));}
  .churn-chart-axis-y,.churn-chart-svg {height:calc(86.2px - var(--n3-fit-chart-cut));}
  .churn-chart-axis-x {top:calc(109px - var(--n3-fit-chart-cut));}
  .st-key-dashboard-selection-section .churn-chromosome,
  .st-key-dashboard-selection-section .n3-impact {
    height:calc(210px - var(--n3-fit-bottom-cut));min-height:calc(210px - var(--n3-fit-bottom-cut));
  }
  .st-key-dashboard-selection-section .churn-chromosome .churn-bits {
    top:calc(69px - var(--n3-fit-bottom-cut)*.5);
  }
  .churn-chromosome-note {top:calc(169px - var(--n3-fit-bottom-cut));}
  .n3-impact .churn-metrics {top:calc(76.5px - var(--n3-fit-bottom-cut)*.6);height:calc(65px - var(--n3-fit-bottom-cut)*.35);}
  .n3-impact .churn-metric {grid-template-rows:24px calc(11px - var(--n3-fit-bottom-cut)*.15) calc(30px - var(--n3-fit-bottom-cut)*.2);}
  .n3-impact .n3-impact-divider {top:calc(150px - var(--n3-fit-bottom-cut));}
  .n3-impact .n3-workspace-link {top:calc(160px - var(--n3-fit-bottom-cut));}
  .st-key-dashboard-selection-section .st-key-dashboard-monitor-section {
    height:calc(210px - var(--n3-fit-bottom-cut))!important;
    min-height:calc(210px - var(--n3-fit-bottom-cut))!important;
    max-height:calc(210px - var(--n3-fit-bottom-cut))!important;
  }
  .st-key-dashboard-monitor-section .churn-console,
  .st-key-dashboard-monitor-section .churn-console-lines {
    height:calc(132px - var(--n3-fit-bottom-cut))!important;
    min-height:calc(132px - var(--n3-fit-bottom-cut))!important;
    max-height:calc(132px - var(--n3-fit-bottom-cut))!important;
  }
}
/* I7.9 — Métricas: 197:288, 334:10804, 334:11057, 334:11310 e 364:54832.
   Colunas compartilhadas e cabeçalhos semânticos mesmo quando ocultos. */
/* O Markdown nativo aplica margin-bottom:-1rem. No trace de 1366 px,
   a caixa da síntese termina em y=733, mas a superfície corta em y=717.
   Remover a margem negativa somente no conteúdo das métricas. */
.st-key-dashboard-prediction-tabs [data-testid="stMarkdownContainer"]:has(.n3-metrics) {
  margin:0!important;padding:0!important;
}
/* O grupo React Aria é o pai efetivo das abas, observado no trace.
   Quando Métricas está ativa, delimitar a rolagem pela altura real do painel. */
@media(min-width:1024px) {
  .st-key-dashboard-prediction-tabs [data-testid="stTabs"] > [data-orientation="horizontal"]:has(> [role="tabpanel"] .n3-metrics) {
    flex:1 1 auto!important;min-height:0!important;height:100%!important;overflow:hidden!important;
  }
  .st-key-dashboard-prediction-tabs [role="tabpanel"]:has(.n3-metrics) {
    box-sizing:border-box!important;flex:1 1 auto!important;min-height:0!important;
  }
}
.stApp .n3-metrics {
  display:flex;flex-direction:column;gap:12px;min-width:0;
  --n3-metric-col-base:220px;--n3-metric-col-gen:220px;
  --n3-metric-row:34px;--n3-metric-label-size:16px;
  --n3-metric-section-head:24px;--n3-metric-table-head:24px;
  --n3-metric-support-line:22px;
}
.stApp .n3-metrics-header {
  background:transparent;border:0;border-radius:0;padding:0;margin:0;
  display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;min-width:0;
}
.stApp .n3-metrics-header > p {flex:1 1 auto;min-width:0;}
.stApp .n3-metrics-header > .n3-history-note {flex:none;margin-left:auto;}
@media(max-width:699px) {
  .stApp .n3-metrics-header > p {flex-basis:100%;}
}
.stApp .n3-metrics-header h3 {margin:0;font:600 15px/20px var(--n3-font-ui);}
.stApp .n3-metrics-header p {
  margin:0;font-size:14px;line-height:var(--n3-metric-support-line);color:var(--n3-muted);
}
.n3-metrics-sr-only {
  position:absolute!important;width:1px!important;height:1px!important;
  padding:0!important;margin:-1px!important;overflow:hidden!important;
  clip-path:inset(50%)!important;white-space:nowrap!important;border:0!important;
}
.n3-metrics-divider {height:1px;flex:none;background:var(--n3-surface-alt);}
.n3-metrics-group {position:relative;display:flex;flex-direction:column;gap:8px;min-width:0;}
/* Os h4 nativos do Markdown recebem padding vertical do Streamlit.
   A caixa de 42 px observada no Chromium inclui esse espaço extra. */
.stApp .n3-metrics .n3-metrics-section {
  box-sizing:border-box!important;padding:0!important;margin:0!important;
  font-size:13px!important;font-weight:600!important;line-height:18px!important;color:var(--n3-muted);
  height:var(--n3-metric-section-head)!important;
  min-height:var(--n3-metric-section-head)!important;
  max-height:var(--n3-metric-section-head)!important;
  flex:none;display:flex;align-items:center;
}
.stApp .n3-metrics .n3-metrics-table {
  box-sizing:border-box;width:100%;max-width:100%;margin:0;padding:0;
  border:0;border-radius:0;border-collapse:separate;border-spacing:0;
  table-layout:fixed;background:transparent;font-family:var(--n3-font-ui);
}
.n3-metrics-table col.n3-metric-base {width:var(--n3-metric-col-base);}
.n3-metrics-table col.n3-metric-gen {width:var(--n3-metric-col-gen);}
.stApp .n3-metrics .n3-metrics-table th,.stApp .n3-metrics .n3-metrics-table td {
  box-sizing:border-box;background:transparent;border:0;
  padding:0;vertical-align:middle;line-height:20px;
  overflow-wrap:normal;word-break:normal;
}
.stApp .n3-metrics .n3-metrics-table th:first-child {width:auto;text-align:left;}
.stApp .n3-metrics .n3-metrics-table thead th {
  height:var(--n3-metric-table-head);font-size:13px;line-height:18px;
  font-weight:600;color:var(--n3-muted);text-align:right;
}
.stApp .n3-metrics .n3-metrics-table thead th:first-child {text-align:left;}
.stApp .n3-metrics .n3-metrics-test .n3-metrics-table thead tr th {padding-bottom:8px;height:calc(var(--n3-metric-table-head) + 8px);}
.stApp .n3-metrics .n3-metrics-table tbody tr,
.stApp .n3-metrics .n3-metrics-table tbody tr > * {height:var(--n3-metric-row);}
/* Ocultar apenas o texto dos cabeçalhos repetidos. O thead conserva
   a semântica de tabela, mas suas células não reservam espaço visual. */
.stApp .n3-metrics .n3-metrics-table .n3-metrics-hidden-head,
.stApp .n3-metrics .n3-metrics-table .n3-metrics-hidden-head tr,
.stApp .n3-metrics .n3-metrics-table .n3-metrics-hidden-head th {
  height:0!important;min-height:0!important;padding:0!important;border:0!important;
  line-height:0!important;font-size:0!important;
}
.stApp .n3-metrics .n3-metrics-table tbody th {
  font-size:var(--n3-metric-label-size);font-weight:400;color:var(--n3-secondary);padding-right:4px;
}
.stApp .n3-metrics .n3-metrics-table tbody td {
  font-size:16px;font-weight:600;color:var(--n3-text);text-align:right;white-space:nowrap;
  font-variant-numeric:tabular-nums;
}
.stApp .n3-metrics .n3-metrics-test tbody tr:first-child th,
.stApp .n3-metrics .n3-metrics-cv tbody th {font-weight:600;color:var(--n3-text);}
.stApp .n3-metrics .n3-metrics-test tbody tr:not(:last-child) > * {
  border-bottom:1px solid var(--n3-surface-alt);
  height:calc(var(--n3-metric-row) + 1px);
}
.stApp .n3-metrics .n3-metrics-note {
  margin:0;font-size:14px;line-height:17px;min-height:28px;color:var(--n3-muted);
}
.stApp .n3-metrics .n3-metrics-summary {
  margin:0;border:0;border-radius:4px;background:var(--n3-elevated);
  min-height:40px;padding:8px 12px;box-sizing:border-box;
  display:flex;align-items:center;
}
.stApp .n3-metrics .n3-metrics-summary p {
  margin:0;font-size:15px;line-height:24px;color:var(--n3-secondary);
}
@media(max-width:1365px) {
  .stApp .n3-metrics {
    --n3-metric-col-base:78px;--n3-metric-col-gen:92px;
    --n3-metric-row:48px;--n3-metric-label-size:14px;
    --n3-metric-section-head:18px;--n3-metric-table-head:38px;
    --n3-metric-support-line:17px;
  }
  .stApp .n3-metrics .n3-metrics-note {min-height:17px;}
  .stApp .n3-metrics .n3-metrics-summary {min-height:33px;}
  .stApp .n3-metrics .n3-metrics-summary p {line-height:17px;}
}
@media(max-width:699px) {
  .stApp .n3-metrics .n3-metrics-note {min-height:34px;}
}
@media(max-width:389px) {
  .stApp .n3-metrics .n3-metrics-note {min-height:51px;}
}
/* I7.10 — Metodologia: 264:834 e variantes 334:10877,
   334:11130, 334:11383 e 364:54835. O texto pode crescer naturalmente. */
.st-key-dashboard-prediction-tabs [data-testid="stMarkdownContainer"]:has(.n3-methodology) {
  margin:0!important;padding:0!important;
}
@media(min-width:1024px) {
  .st-key-dashboard-prediction-tabs [data-testid="stTabs"] > [data-orientation="horizontal"]:has(> [role="tabpanel"] .n3-methodology) {
    flex:1 1 auto!important;min-height:0!important;height:100%!important;overflow:hidden!important;
  }
}
.stApp .n3-methodology {display:flex;flex-direction:column;gap:24px;min-width:0;}
.stApp .n3-methodology .n3-method-stats {
  display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;
}
.stApp .n3-methodology .n3-method-stats > div {
  box-sizing:border-box;height:96px;min-width:0;border:1px solid var(--n3-surface-alt);
  border-radius:5px;background:var(--n3-control);padding:16px 7px 0;
  display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;
}
.stApp .n3-methodology .n3-method-stats strong {
  display:block;font-size:24px;line-height:30px;font-weight:600;color:var(--n3-text);
}
.stApp .n3-methodology .n3-method-stats span {
  font-size:12px;line-height:17px;color:var(--n3-muted);font-weight:400;
}
.n3-method-columns {display:grid;grid-template-columns:minmax(0,1fr) 1px minmax(0,1fr);gap:24px;align-items:start;}
.n3-method-divider {align-self:stretch;background:var(--n3-surface-alt);}
.n3-method-column {min-width:0;display:flex;flex-direction:column;gap:16px;}
.stApp .n3-methodology .n3-method-column-title {
  margin:0!important;padding:0!important;font-size:14px!important;line-height:20px!important;
  font-weight:400!important;color:var(--n3-muted);height:20px;
}
.n3-method-topics {display:flex;flex-direction:column;gap:32px;min-width:0;}
.stApp .n3-methodology .n3-method-card {
  display:flex;flex-direction:column;gap:8px;background:transparent;border:0;border-radius:0;padding:0!important;margin:0;
}
.stApp .n3-methodology .n3-method-card-title {
  margin:0!important;padding:0!important;font-size:16px!important;font-weight:600!important;
  line-height:22px!important;color:var(--n3-text);
}
.stApp .n3-methodology .n3-method-card p {
  margin:0!important;padding:0!important;font-size:14px!important;line-height:20px!important;
  font-weight:400;color:var(--n3-muted);overflow-wrap:break-word;
}
.stApp .n3-methodology .n3-method-formula {
  box-sizing:border-box;min-height:54px;background:var(--n3-control);
  border:1px solid var(--n3-surface-alt);border-radius:5px;padding:7px 11px;
}
.stApp .n3-methodology .n3-formula {font-size:15px;line-height:22px;font-weight:600;color:var(--n3-text);}
.n3-method-formula-note {font-size:12px;line-height:16px;color:var(--n3-muted);}
.stApp .n3-methodology .n3-method-source {
  display:inline-flex;align-items:center;gap:6px;align-self:flex-start;
  color:var(--n3-secondary)!important;font-size:13px;line-height:19px;text-decoration:none;
}
.n3-method-source svg {flex:0 0 14px;width:14px;height:14px;}
.stApp .n3-methodology .n3-method-source:hover {color:var(--n3-text)!important;text-decoration:underline;}
.n3-method-source:focus-visible {outline:2px solid #79A9F5;outline-offset:2px;}
@media(min-width:1366px) {
  .n3-method-card {min-height:90px;}
  .n3-method-limitations .n3-method-card:last-child {min-height:70px;}
}
@media(min-width:700px) and (max-width:1023px) {
  .stApp .n3-methodology .n3-method-stats {gap:12px;}
}
@media(min-width:700px) and (max-width:1023px), (max-width:699px) {
  .n3-method-card {min-height:110px;}
  .n3-method-limitations .n3-method-card:last-child {min-height:90px;}
}
@media(min-width:1024px) and (max-width:1365px), (max-width:699px) {
  .stApp .n3-methodology .n3-method-stats {grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}
  .n3-method-columns {grid-template-columns:minmax(0,1fr);gap:24px;}
  .n3-method-divider {display:none;}
}
@media(min-width:1024px) and (max-width:1365px) {
  .n3-method-pipeline .n3-method-card {min-height:90px;}
  .n3-method-pipeline .n3-method-card:first-child,.n3-method-limitations .n3-method-card {min-height:70px;}
}
@media(max-width:389px) {
  .n3-method-pipeline .n3-method-card:nth-child(2),
  .n3-method-pipeline .n3-method-card:nth-child(3),
  .n3-method-limitations .n3-method-card:nth-child(3) {min-height:130px;}
}
/* I7.11-R / I7.12 — ajuste de altura das abas textuais em desktop.
   As referências de 768 px e variantes empilhadas mantêm a geometria.
   Reduzir apenas espaço livre, mantendo fontes, entrelinhas, dados e
   rolagem acessível sempre que o conteúdo efetivamente exigir. */
@media(min-width:1366px) and (min-height:700px) and (max-height:767px) {
  .stApp .n3-metrics,.stApp .n3-methodology {
    --n3-textual-deficit:calc(768px - 100dvh);
  }
  .stApp .n3-metrics {
    gap:clamp(6px,calc(12px - var(--n3-textual-deficit)/8),12px);
    --n3-metric-row:clamp(29px,calc(34px - var(--n3-textual-deficit)/14),34px);
  }
  .stApp .n3-methodology {
    gap:clamp(12px,calc(24px - var(--n3-textual-deficit)/6),24px);
  }
  .n3-methodology .n3-method-topics {
    gap:clamp(14px,calc(32px - var(--n3-textual-deficit)/4),32px);
  }
  .n3-methodology .n3-method-column {
    gap:clamp(10px,calc(16px - var(--n3-textual-deficit)/12),16px);
  }
}
/* I7.13 — manter o contorno inferior inteiro na composição de desktop.
   A margem de 12 px inclui o contorno externo de 1 px. O grupo das abas
   deve usar a altura disponível, como em Métricas e Metodologia. */
@media(min-width:1024px) {
  .st-key-dashboard-workspace:has([role="tabpanel"] .st-key-dashboard-prediction-panel) {
    padding-bottom:11px!important;
  }
  .st-key-dashboard-prediction-tabs [data-testid="stTabs"] > [data-orientation="horizontal"]:has(> [role="tabpanel"] .st-key-dashboard-prediction-panel) {
    flex:1 1 auto!important;min-height:0!important;height:100%!important;overflow:hidden!important;
  }
  .st-key-dashboard-prediction-tabs [role="tabpanel"]:has(.st-key-dashboard-prediction-panel) {
    box-sizing:border-box!important;flex:1 1 auto!important;min-height:0!important;
  }
}
.st-key-dashboard-monitor-section [data-testid="stMarkdownContainer"]:has(.churn-console) {
  margin:0!important;padding:0!important;
}
.st-key-dashboard-monitor-section .churn-console-lines {
  border:1px solid var(--n3-line);padding:8px 9px;
}
/* I8.5-M-R2: abertura montada junto à primeira folha de estilo, fora da grade. */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] >
:is([data-testid="stElementContainer"],[data-testid="stLayoutWrapper"]):has(#n3-startup) {
  display:block!important;position:fixed!important;inset:0!important;width:100%!important;
  height:0!important;min-height:0!important;overflow:visible!important;z-index:12000;pointer-events:none;
}
#n3-startup {position:fixed;inset:0;z-index:12000;display:grid;place-items:center;
  background:#000;color:var(--n3-text);pointer-events:auto;opacity:1;visibility:visible;
  font-family:var(--n3-font-ui);text-align:center;
  animation:n3-startup-failsafe-overlay 12s step-end forwards;}
#n3-startup .n3-startup-content {width:min(300px,calc(100vw - 48px));display:flex;
  flex-direction:column;align-items:center;gap:12px;}
#n3-startup svg {display:block;width:56px;height:56px;}
#n3-startup .n3-startup-scan {animation:n3-startup-scan 1200ms ease-in-out infinite alternate;}
#n3-startup strong {font:600 20px/26px var(--n3-font-ui);color:var(--n3-text);}
#n3-startup .n3-startup-note {font:400 13px/18px var(--n3-font-ui);color:var(--n3-muted);}
html:not([data-n3-startup]) .st-key-dashboard-shell {
  visibility:hidden;pointer-events:none;
  animation:n3-startup-failsafe-shell 12s step-end forwards;
}
html[data-n3-startup="revealing"] #n3-startup {
  animation:none;opacity:0;transition:opacity 240ms cubic-bezier(.2,0,.38,.9);
}
html[data-n3-startup="revealing"] .st-key-dashboard-shell {pointer-events:none;}
html[data-n3-startup="ready"] #n3-startup,
html:has([data-testid="stException"]) #n3-startup {
  animation:none;visibility:hidden;opacity:0;pointer-events:none;
}
html:has([data-testid="stException"]) .st-key-dashboard-shell {
  animation:none;visibility:visible;pointer-events:auto;
}
html[data-n3-startup="ready"] #n3-startup .n3-startup-scan,
html:has([data-testid="stException"]) #n3-startup .n3-startup-scan {animation:none;}
@keyframes n3-startup-scan {from {transform:translateY(-10px);} to {transform:translateY(10px);}}
@keyframes n3-startup-failsafe-overlay {to {visibility:hidden;pointer-events:none;opacity:0;}}
@keyframes n3-startup-failsafe-shell {to {visibility:visible;pointer-events:auto;}}
@media(prefers-reduced-motion:reduce) {
  #n3-startup .n3-startup-scan {animation:none;}
  html[data-n3-startup="revealing"] #n3-startup {transition:none;}
}
/* A primeira geração tem dois valores reais e ainda não tem segmento. */
.churn-chart-svg[data-n3-generation-count="1"] .n3-chart-point circle {visibility:visible;}
</style>
<div id="n3-startup" role="status" aria-live="polite">
  <div class="n3-startup-content">
    <svg viewBox="0 0 42 42" aria-hidden="true" focusable="false">
      <path d="M1 12V6Q1 1 6 1H12 M30 1H36Q41 1 41 6V12 M41 30V36Q41 41 36 41H30 M12 41H6Q1 41 1 36V30" fill="none" stroke="currentColor" stroke-width="1.5"/>
      <rect class="n3-startup-scan" x="9" y="20" width="24" height="2" rx="1" fill="currentColor"/>
    </svg>
    <strong>Previsão de cancelamento</strong>
    <span class="n3-startup-note">Preparando a aplicação…</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)


def _ensure_examples() -> None:
    """Inicializa a coleção e migra o perfil de sessões Streamlit anteriores."""
    if "example_profiles" in st.session_state:
        return
    examples = initial_examples(ROOT)
    active = st.session_state.get("profile_choice")
    if active in examples and "customer_values" in st.session_state:
        examples[active]["values"] = st.session_state["customer_values"].copy()
    st.session_state["example_profiles"] = examples


def _save_active_example() -> None:
    """Conserva o rascunho completo antes de trocar o exemplo."""
    name = st.session_state.get("profile_choice")
    if (name in st.session_state.get("example_profiles", {})
            and "customer_values" in st.session_state):
        st.session_state["example_profiles"][name]["values"] = _form_data()


def _apply_profile(profile_name: str, *, preserve_previous: bool = True) -> None:
    _ensure_examples()
    examples = st.session_state["example_profiles"]
    if profile_name not in examples:
        raise ValueError(f"Exemplo desconhecido: {profile_name}")
    if preserve_previous:
        _save_active_example()
    values = examples[profile_name]["values"].copy()
    st.session_state["profile_choice"] = profile_name
    st.session_state["customer_values"] = values.copy()
    for feature in FEATURE_COLUMNS:
        st.session_state[f"field_{feature}"] = values[feature]
    st.session_state["field_total_missing"] = values["total_missing"]
    # A chave do componente textual de Tempo precisa mudar ao carregar valores.
    st.session_state["tenure_revision"] = st.session_state.get("tenure_revision", 0) + 1
    st.session_state["workflow_run"] = None
    st.session_state["workflow_attempt"] = None
    st.session_state["prediction_error"] = None


def _select_example(name: str) -> None:
    if name != st.session_state["profile_choice"]:
        _apply_profile(name)


def _create_example() -> None:
    _ensure_examples()
    values = _form_data()
    _save_active_example()
    name = append_example(st.session_state["example_profiles"], values)
    _apply_profile(name)


def _reset_profile() -> None:
    _ensure_examples()
    name = st.session_state["profile_choice"]
    entry = st.session_state["example_profiles"][name]
    entry["values"] = entry["original"].copy()
    _apply_profile(name, preserve_previous=False)


def _is_profile_pristine() -> bool:
    _ensure_examples()
    return is_original(
        st.session_state["example_profiles"],
        st.session_state["profile_choice"],
        _form_data(),
    )


def _delete_active_example() -> str:
    """Remove o exemplo selecionado, seleciona o anterior e invalida a previsão."""
    _ensure_examples()
    current = st.session_state["profile_choice"]
    previous = delete_example(st.session_state["example_profiles"], current)
    # A entrada excluída deixou de existir e as posteriores foram renumeradas:
    # nunca salvar os widgets antigos sob a chave do novo exemplo.
    _apply_profile(previous, preserve_previous=False)
    return previous


def _ensure_widget_field(feature: str) -> None:
    """Recupera o valor salvo quando o Streamlit recria um widget de outra aba."""
    key = f"field_{feature}"
    if key not in st.session_state:
        st.session_state[key] = st.session_state["customer_values"][feature]


def _remember_field(feature: str) -> None:
    """Persiste edições independentemente da existência do widget na tela."""
    saved = st.session_state["customer_values"].copy()
    saved[feature] = st.session_state[f"field_{feature}"]
    st.session_state["customer_values"] = saved
    st.session_state["prediction_error"] = None
    attempt = st.session_state.get("workflow_attempt")
    if attempt is not None and attempt["phase"] == "failed":
        st.session_state["workflow_attempt"] = None
    _save_active_example()


def _on_tenure_component_change() -> None:
    """Sincroniza meses antes de cada rerun, mantendo a entrada e o modelo coerentes."""
    key = f'n3-tenure-{st.session_state["tenure_revision"]}'
    component = st.session_state.get(key, {})
    changed = component.get("value") if hasattr(component, "get") else None
    if changed is None:
        return
    value = max(0, min(999, int(changed)))
    if value != st.session_state["field_tenure"]:
        st.session_state["field_tenure"] = value
        _remember_field("tenure")


def _on_service_change(feature: str) -> None:
    _remember_field(feature)
    revised = align_services(st.session_state["customer_values"], changed=feature)
    st.session_state["customer_values"] = revised
    dependents = ("MultipleLines",) if feature == "PhoneService" else INTERNET_FEATURES
    for name in dependents:
        st.session_state[f"field_{name}"] = revised[name]
    _save_active_example()


def _form_data() -> dict:
    data = st.session_state["customer_values"].copy()
    # Preserva também edições diretas no estado dos controles ativos.
    for name in (*FEATURE_COLUMNS, "total_missing"):
        key = f"field_{name}"
        if key in st.session_state:
            data[name] = st.session_state[key]
    return data


def _select_field(feature: str, *, disabled: bool = False, help_text: str | None = None) -> None:
    _ensure_widget_field(feature)
    callback = _on_service_change if feature in ("InternetService", "PhoneService") else _remember_field
    st.selectbox(
        LABELS[feature], options_for(feature), format_func=label_for,
        key=f"field_{feature}", on_change=callback, args=(feature,),
        disabled=disabled, help=help_text,
    )


DETAIL_TABS = {
    "Perfil": PROFILE_FEATURES,
    "Conta": BILLING_FEATURES,
    "Serviços": (
        "PhoneService", "MultipleLines", "OnlineSecurity",
        "OnlineBackup", "DeviceProtection",
    ),
    "Extras": ("TechSupport", "StreamingTV", "StreamingMovies"),
}


def _render_client_details() -> None:
    with st.container(key="dashboard-detail-tabs", border=False):
        # A seleção da aba pertence ao estado do widget: reruns provocados
        # pelos campos não podem devolver o usuário automaticamente a Perfil.
        tabs = st.tabs(list(DETAIL_TABS), key="dashboard_client_active_tab",
                       on_change="rerun")
        for name, tab in zip(DETAIL_TABS, tabs):
            with tab:
                with st.container(key=f"dashboard-detail-fields-{list(DETAIL_TABS).index(name)}", border=False):
                    for feature in DETAIL_TABS[name]:
                        if feature == "TotalCharges":
                            # Campo numérico renderizado abaixo, com a opção de valor ausente.
                            continue
                        disabled = (
                            feature == "MultipleLines"
                            and st.session_state["customer_values"]["PhoneService"] == "No"
                        ) or (
                            feature in INTERNET_FEATURES
                            and st.session_state["customer_values"]["InternetService"] == "No"
                        )
                        help_text = (
                            "Indisponível quando o cliente não possui telefone."
                            if feature == "MultipleLines" and disabled else
                            "Indisponível sem serviço de internet."
                            if feature in INTERNET_FEATURES and disabled else None
                        )
                        _select_field(feature, disabled=disabled, help_text=help_text)

                    if name == "Conta":
                        _ensure_widget_field("total_missing")
                        st.checkbox(
                            "Total cobrado indisponível",
                            key="field_total_missing",
                            on_change=_remember_field, args=("total_missing",),
                        )
                        _ensure_widget_field("TotalCharges")
                        st.number_input(
                            LABELS["TotalCharges"], min_value=0.0, step=1.0,
                            format="%.2f", key="field_TotalCharges",
                            on_change=_remember_field, args=("TotalCharges",),
                            disabled=st.session_state["field_total_missing"],
                        )


def _validation_errors() -> dict[str, str]:
    return form_errors(_form_data())


def _current_customer() -> dict | None:
    if _validation_errors():
        return None
    try:
        return model_input(_form_data())
    except ValueError:
        return None


def _render_client_feedback(errors: dict[str, str]) -> None:
    if errors:
        first, message = next(iter(errors.items()))
        tab = next((name for name, features in DETAIL_TABS.items() if first in features), None)
        location = f" ({tab})" if tab else ""
        count = len(errors)
        prefix = "1 campo inválido" if count == 1 else f"{count} campos inválidos"
        descriptors = "".join(
            f'<span hidden id="n3-validation-{escape(feature)}" '
            f'data-n3-error-label="{escape(LABELS[feature], quote=True)}" '
            f'data-n3-error-tab="{escape(next((n for n, fs in DETAIL_TABS.items() if feature in fs), ""), quote=True)}">'
            f'{escape(detail)}</span>'
            for feature, detail in errors.items()
        )
        st.markdown(
            '<div class="n3-client-validation" id="n3-client-validation" role="status" '
            'style="color:#79A9F5;font-size:12px;line-height:17px">'
            f'{prefix} · {escape(LABELS[first] + location)}: {escape(message)} '
            '<a class="n3-validation-jump" href="#n3-client-validation">Corrigir</a>'
            f'{descriptors}</div>',
            unsafe_allow_html=True,
        )
    elif st.session_state.get("prediction_error") and (
        st.session_state.get("workflow_attempt") or {}
    ).get("phase") == "failed":
        st.markdown(
            '<div role="status" style="color:#E94B75;font-size:12px;line-height:17px">'
            f'{escape(st.session_state["prediction_error"])}</div>', unsafe_allow_html=True,
        )


def _is_stale(run: dict) -> bool:
    return _current_customer() != run["customer"]


def _format_probability(entry: dict) -> tuple[str, str, str]:
    probability = max(0, min(100, float(entry["probabilidade_cancelamento"]) * 100))
    label = "Cancelamento" if entry["classe"] == 1 else "Permanência"
    semantics = "is-negative" if entry["classe"] == 1 else "is-positive"
    return f"{probability:.2f}".replace(".", ",") + "%", label, semantics


def _render_workspace_heading(status: str, *, slot) -> None:
    """Cabeçalho sem indicador duplicado; o Status comunica o resultado.
    
    data-run-state preserva o contrato interno de bloqueio e sincronização.
    """
    slot.markdown(
        f'<header class="churn-workspace-heading" data-run-state="{status}">'
        '<div class="churn-panel-heading" role="heading" aria-level="2">Previsão</div>'
        '</header>',
        unsafe_allow_html=True,
    )


def _render_status(status: str, data: dict | None, *, slot, phase: str = "") -> None:
    values = status_values(data, now=perf_counter())
    title, symbol, semantic = {
        "idle": ("Aguardando", "play", ""),
        "running": ("Em execução", "activity", "is-running"),
        "stale": ("Dados alterados", "renew", "is-stale"),
        "invalid": ("Dados inválidos", "warning--alt", "is-invalid"),
        "error": ("Falha na execução", "close", "is-error"),
        "complete": ("Previsão concluída", "checkmark", ""),
    }[status]
    if status == "complete" and data is not None:
        _, outcome, semantic = probability_values(data["predictions"]["genetico"])
        title = "Cancelamento previsto" if outcome == "Cancelamento" else "Permanência prevista"
    elapsed = values["elapsed"]
    time = "—" if elapsed is None else f"{elapsed:.1f}".replace(".", ",")
    historical = status in ("stale", "invalid") and data is not None
    time_note = "Última execução · " if historical else ""
    time_suffix = " s" if historical else " s decorridos"
    completed = values["generations"]
    total = GeneticConfig().generations
    selected = values["selected"]
    count = "—" if selected is None else str(selected)
    reduction = "—" if selected is None else f"−{values['reduction']:.1f}%".replace(".", ",")
    feature_label = "Características indisponíveis" if selected is None else f"{selected} de {len(FEATURE_COLUMNS)} características"
    # Durante as fases anteriores/posteriores à busca, manter a etapa real
    # visível no cabeçalho. Durante a busca, a legenda segue o frame mestre.
    progress_label = (phase if phase and phase != "Buscando subconjuntos de características"
                      else "Gerações concluídas")
    segments = "".join(
        f'<span class="{"is-done" if i < completed else ""}" aria-hidden="true"></span>'
        for i in range(total)
    )
    slot.markdown(
        f'<section class="n3-status" data-n3-status="{status}" aria-label="Status da previsão">'
        '<div class="n3-status-primary">'
        f'<div class="n3-status-identity {semantic}"><span class="n3-status-icon {semantic}" aria-hidden="true">{status_icon(symbol)}</span>'
        f'<div><div class="n3-status-title" role="status">{escape(title)}</div>'
        f'<div class="n3-status-note n3-status-time">{time_note}<span class="n3-search-time">{time}</span>{time_suffix}</div></div></div>'
        f'<div class="n3-status-progress" title="{escape(phase or progress_label, quote=True)}">'
        '<div class="n3-status-progress-head">'
        f'<span class="n3-status-generations">{completed}</span><span class="n3-status-total">/ {total}</span>'
        f'<span class="n3-status-progress-label">{escape(progress_label)}</span></div>'
        f'<div class="n3-status-segments" role="progressbar" aria-label="Gerações concluídas" '
        f'aria-valuemin="0" aria-valuemax="{total}" aria-valuenow="{completed}">{segments}</div></div></div>'
        '<div class="n3-status-indicators">'
        f'<div class="n3-status-stat"><div class="n3-status-number n3-subset-count">{values["subsets"]}</div>'
        '<div class="n3-status-note">Subconjuntos</div></div>'
        f'<div class="n3-status-stat"><div class="n3-status-feature-values" aria-label="{feature_label}" title="{feature_label}">'
        f'<span class="n3-status-number n3-feature-count">{count}</span><span class="n3-status-reduction">{reduction}</span></div>'
        '<div class="n3-status-note">Características</div></div></div></section>',
        unsafe_allow_html=True,
    )


def _tooltip_attribute_text(value: str) -> str:
    # st.markdown interpreta linhas em branco antes de analisar HTML.
    # Manter atributos em uma linha; o parser HTML decodifica as entidades.
    return escape(value, quote=True).replace("\r", "&#13;").replace("\n", "&#10;")


def _tooltip_attributes(title: str, body: str, *, kind: str = "analytic") -> str:
    return (f'data-n3-tip="{kind}" data-n3-tip-title="{_tooltip_attribute_text(title)}" '
            f'data-n3-tip-body="{_tooltip_attribute_text(body)}"')


def _analytic_tooltip_attributes(title: str, fields: tuple[tuple[str, str], ...]) -> str:
    body = " · ".join(f"{label}: {value}" for label, value in fields)
    payload = _tooltip_attribute_text(json.dumps(fields, ensure_ascii=False))
    return _tooltip_attributes(title, body) + f' data-n3-tip-fields="{payload}"'


INFO_TOOLTIPS = {
    "reference": (
        "Modelo de referência",
        (
            "Regressão logística treinada com todas as 19 características disponíveis.\n\n"
            "Serve como referência para avaliar o desempenho do modelo com seleção genética.\n\n"
            "Probabilidades a partir de 50% indicam previsão de cancelamento."
        ),
    ),
    "genetic": (
        "Modelo com seleção genética",
        (
            "Regressão logística treinada com as características selecionadas pelo algoritmo genético.\n\n"
            "Busca equilibrar desempenho preditivo e redução da quantidade de características utilizadas.\n\n"
            "Probabilidades a partir de 50% indicam previsão de cancelamento."
        ),
    ),
    "chromosome": (
        "Cromossomos",
        (
            "Cada cromossomo representa uma combinação de características candidatas ao treinamento do modelo.\n\n"
            "Cada um dos 19 genes indica inclusão (1) ou exclusão (0). Travessões indicam que ainda não há candidato disponível.\n\n"
            "Durante a busca, são exibidos os candidatos em avaliação. Ao final, permanece aquele com o maior fitness encontrado."
        ),
    ),
    "differences": (
        "Diferenças entre modelos",
        (
            "Compara o desempenho dos dois modelos no mesmo conjunto de teste, subtraindo os resultados da referência dos resultados da seleção genética.\n\n"
            "F1-score: equilíbrio entre precisão e recall.\nRecall: proporção dos cancelamentos corretamente identificados.\nFalsos negativos: cancelamentos que o modelo deixou de identificar.\n\n"
            "Valores maiores de F1-score e recall e menores de falsos negativos são desejáveis."
        ),
    ),
}


def _info_tooltip(key: str) -> str:
    title, body = INFO_TOOLTIPS[key]
    return (f'<button type="button" class="n3-info-trigger" '
            f'aria-label="{escape("Informações: " + title, quote=True)}" '
            f'{_tooltip_attributes(title, body, kind="info")}>'
            + carbon_icon("information") + '</button>')


def _render_prediction_comparison(run: dict | None, status: str, *, slot) -> None:
    """Usa probabilidade de churn e classe real, sem reaproveitar previsões antigas."""
    ready = run is not None and status == "complete"
    unavailable = {"stale": "Desatualizada", "invalid": "Indisponível",
                   "error": "Indisponível"}.get(status, "—")

    def result(model: str, tip_key: str, entry: dict | None) -> str:
        probability, outcome, semantic = probability_values(entry)
        if probability is None:
            value = escape(unavailable)
            value_class = "is-unavailable is-empty" if unavailable == "—" else "is-unavailable"
            fill = ""
            accessible = "Probabilidade ainda indisponível"
        else:
            value = f"{probability:.2f}".replace(".", ",") + '<span class="n3-prob-suffix">%</span>'
            value_class = semantic
            fill = f'<div class="n3-risk-fill {semantic}" style="width:{probability:.8f}%"></div>'
            accessible = f"Probabilidade de cancelamento: {probability:.2f}%".replace(".", ",")
        return (f'<div class="churn-model" aria-label="{escape(model)}">'
                f'<div class="churn-model-name">{escape(model)}'
                + _info_tooltip(tip_key)
                + '</div>'
                f'<div class="churn-prediction-value {value_class}" aria-label="{escape(accessible + (f" · Classe: {outcome}" if outcome else ""), quote=True)}">{value}</div>'
                '<div class="churn-outcome">Probabilidade de cancelamento</div>'
                f'<div class="n3-risk-track" role="img" aria-label="{escape(accessible, quote=True)}">'
                f'{fill}<span class="n3-risk-threshold" aria-hidden="true"></span></div>'
                '<div class="n3-risk-scale" aria-hidden="true"><span>0%</span><span>50%</span><span>100%</span></div></div>')

    alert = (
        '<div class="churn-state" role="status">Dados alterados</div>'
        if status == "stale" else
        '<div class="churn-state is-error" role="status">Erro</div>'
        if status == "error" else
        '<div class="churn-state" role="status">Dados inválidos</div>'
        if status == "invalid" else ""
    )
    predictions = run["predictions"] if ready else {}
    markup = ('<section class="churn-comparison" aria-label="Comparação dos modelos">'
              f'{alert}<div class="churn-models">'
              + result("Referência", "reference", predictions.get("baseline"))
              + result("Seleção genética", "genetic", predictions.get("genetico"))
              + '</div></section>')
    slot.markdown(markup, unsafe_allow_html=True)


def _render_console(events: list[str], *, slot, message: str = "") -> None:
    # A janela do Monitor contém exclusivamente os últimos eventos reais.
    rows = []
    for line in reversed(events[-9:]):
        kind = ("is-result" if line.startswith("[FIM]") else
                "is-step" if line.startswith("[GERAÇÃO]") else "")
        rows.append(f'<span class="churn-log-line {kind}">{escape(line)}</span>')
    # Aviso visual separado dos eventos; nunca incluído no arquivo exportado.
    notice = f'<span class="n3-monitor-notice">{escape(message)}</span>' if message else ""
    markup = ('<section class="churn-console" aria-label="Eventos da busca genética">'
              + f'<div class="churn-console-lines" role="region" aria-label="Eventos recentes" '
              f'tabindex="0" data-n3-log-count="{len(events)}">'
              + notice + "".join(rows) + '</div></section>')
    slot.markdown(markup, unsafe_allow_html=True)


def _render_logs(events: list[str], slots: dict, *, historical: bool = False,
                 message: str = "", status: str = "running") -> None:
    _render_console(events, slot=slots["console"], message=message)
    rows = []
    for line in events:
        kind = ("is-emphasis" if line.startswith(("[GERAÇÃO]", "[FIM]")) else
                "is-error" if line.startswith("[ERRO]") else
                "is-detail" if line.startswith("[G") else "")
        rows.append(f'<span class="n3-terminal-event {kind}">{escape(line)}</span>')
    # O texto selecionável permanece integral e com separadores originais.
    body = "\n".join(rows)
    empty = (f'<span class="n3-terminal-empty" aria-hidden="true">{escape(message)}</span>'
             if not events and message else "")
    slots["terminal"].markdown(
        '<div class="n3-terminal-flow">'
        f'<div class="n3-terminal-log" role="region" aria-label="Log cronológico" '
        f'tabindex="0" data-n3-log-count="{len(events)}">{body}</div>{empty}</div>',
        unsafe_allow_html=True,
    )
    note = {
        "idle": "Inicie a previsão para acompanhar os eventos em tempo real.",
        "running": "A saída é atualizada em tempo real. O log completo estará disponível ao encerrar a execução.",
        "complete": "Execução concluída. Baixe o log para consultar os detalhes.",
        "stale": "Histórico da última execução válida. Recalcule a previsão para gerar um novo log.",
        "invalid": "Corrija os campos indicados no cliente antes de iniciar a execução.",
        "error": "Histórico parcial preservado. Baixe o log para diagnosticar a falha ou tente novamente.",
    }[status]
    if historical and status == "invalid":
        note = "Dados inválidos. Histórico da última execução válida preservado."
    slots["terminal_footer"].markdown(
        f'<div class="n3-terminal-footer"><span>{escape(note)}</span>'
        '<span class="n3-terminal-format">.log (UTF-8)</span></div>',
        unsafe_allow_html=True,
    )



def _render_downloads(events: list[str], slots: dict, *, enabled: bool) -> None:
    data = log_bytes(events)
    for key, location in (("monitor_log", "log"), ("terminal_log", "terminal_download")):
        slots[location].download_button(
            "Baixar log", data, file_name="execucao-genetica.log",
            mime="text/plain; charset=utf-8", key=key,
            type="tertiary", disabled=not enabled or not events, on_click="ignore",
            help="Baixar os eventos completos da tentativa (UTF-8)",
        )


def _render_metrics(run: dict | None, slots: dict, *, historical: bool = False) -> None:
    _render_impact(run, slot=slots["technical"], historical=historical)
    _render_technical(run, slot=slots["metrics"], historical=historical, link_metrics=False)


def _historical_note(historical: bool, *, chart: bool = False) -> str:
    """Nota independente do título; abreviação visual no gráfico compacto."""
    if not historical:
        return ""
    if chart:
        return ('<span class="n3-history-note n3-chart-history-note" aria-label="Execução anterior">'
                '<span class="n3-history-full">Execução anterior</span>'
                '<span class="n3-history-short">Histórico</span></span>')
    return '<span class="n3-history-note">Execução anterior</span>'


def _render_chromosome(chromosome: tuple[int, ...] | None, status: str, *, slot,
                       customer: dict | None = None, historical: bool = False) -> None:
    title = chromosome_title(status, chromosome)
    bits = []
    for i, name in enumerate(FEATURE_COLUMNS):
        bit = None if chromosome is None else int(chromosome[i])
        value = gene_value_label(name, customer.get(name) if customer is not None else None)
        state = "Ainda indisponível" if bit is None else ("Incluída (1)" if bit else "Excluída (0)")
        heading = f"Gene {i + 1} · {LABELS[name]}"
        fields = (("Valor do cliente", value), ("Participação no modelo", state))
        description = " · ".join(f"{label}: {value}" for label, value in fields)
        attrs = (_analytic_tooltip_attributes(heading, fields) + ' tabindex="0"'
                 if bit is not None else "")
        bits.append(
            f'<span role="img" class="churn-bit {"is-unavailable" if bit is None else "is-on" if bit else "is-off"}" {attrs} '
            f'aria-label="{escape(heading + " · " + description, quote=True)}">'
            f'{"—" if bit is None else bit}</span>'
        )
    count = "—" if chromosome is None else str(sum(chromosome))
    markup = (f'<section class="churn-chromosome" aria-label="Cromossomo de 19 características · {count} / 19 incluídas">'
              f'<div class="churn-section-top"><h3>{escape(title)}</h3>'
              + _info_tooltip("chromosome")
              + '</div>'
              + _historical_note(historical)
              + f'<div class="churn-bits"><div class="churn-gene-row">{"".join(bits[:10])}</div>'
              f'<div class="churn-gene-row">{"".join(bits[10:])}</div></div>'
              '<div class="churn-chromosome-note">'
              '<span class="churn-gene-key"><span class="churn-gene-sample is-on">1</span>caract. incluída</span>'
              '<span class="churn-gene-key"><span class="churn-gene-sample">0</span>caract. excluída</span>'
              '</div></section>')
    slot.markdown(markup, unsafe_allow_html=True)


def _history_chart(history: list[dict], *, slot, historical: bool = False) -> None:
    """Desenha os pares medidos, na mesma escala, sem preencher gerações ausentes."""
    series = generation_series(history)
    ticks = generation_axis_ticks(series)
    floor, _, ceiling = ticks
    total = GeneticConfig().generations
    # Âncoras da referência: 0,5% e 99,2% da área de coordenadas.
    def x(generation): return 5 + 987 * (generation - 1) / max(1, total - 1)
    def y(value): return 240 * (ceiling - value) / (ceiling - floor)
    def points(index):
        return " ".join(f'{x(row[0]):.2f},{y(row[index]):.2f}' for row in series)
    lines = ""
    if series:
        lines = (f'<polyline class="churn-chart-line n3-f1-line" points="{points(1)}"/>'
                 f'<polyline class="churn-chart-line n3-fitness-line" points="{points(2)}"/>')
    markers = []
    for generation, f1, fitness in series:
        heading = f"Geração {generation}"
        fields = (("F1-score (CV)", generation_measurement_label(f1)),
                  ("Fitness", generation_measurement_label(fitness)))
        body = " · ".join(f"{label}: {value}" for label, value in fields)
        half = 493.5 / max(1, total - 1)
        left, right = max(0, x(generation) - half), min(1000, x(generation) + half)
        markers.append(
            f'<g class="n3-chart-point" tabindex="0" role="img" '
            f'aria-label="{escape(heading + " · " + body, quote=True)}" {_analytic_tooltip_attributes(heading, fields)}>'
            f'<rect class="n3-chart-hit" x="{left:.2f}" y="0" width="{right-left:.2f}" height="240"/>'
            f'<line class="n3-chart-guide" x1="{x(generation):.2f}" x2="{x(generation):.2f}" y1="0" y2="240"/>'
            f'<circle cx="{x(generation):.2f}" cy="{y(fitness):.2f}" r="4" class="n3-chart-dot"/>'
            f'<circle cx="{x(generation):.2f}" cy="{y(f1):.2f}" r="3" fill="#A6A9AE"/></g>'
        )
    grid = ''.join(f'<line x1="0" y1="{i*120}" x2="1000" y2="{i*120}"/>' for i in range(3))
    grid += ''.join(
        f'<line class="n3-chart-grid-vertical" x1="{x(g):.2f}" x2="{x(g):.2f}" y1="-9.5" y2="249.5"/>'
        for g in (1, 5, 10, total)
    )
    title = "Desempenho por geração"
    labels = "".join(
        f'<span style="top:{i*50}%">{format(tick, ".2f").replace(".", ",")}</span>'
        for i, tick in enumerate(reversed(ticks))
    )
    x_labels = "".join(f'<span style="left:{x(g)/10:.5f}%">{g}</span>'
                       for g in (1, 5, 10, total))
    markup = (
        '<section class="churn-chart" aria-label="Evolução do F1 e fitness em validação cruzada">'
        f'<div class="churn-section-top"><h3>{title}</h3>'
        + _historical_note(historical, chart=True)
        + '<div class="n3-chart-legend"><span><i class="n3-f1-key"></i>F1 (CV)</span><span><i></i>Fitness</span></div></div>'
        '<div class="churn-chart-plot"><div class="churn-chart-axis-y">' + labels +
        '</div><div class="churn-chart-plot-main">'
        '<svg class="churn-chart-svg" viewBox="0 0 1000 240" preserveAspectRatio="none" '
        f'role="group" aria-label="{len(series)} gerações observadas" data-n3-generation-count="{len(series)}">'
        f'<g class="churn-chart-grid">{grid}</g>{lines}{"".join(markers)}</svg>'
        f'<div class="churn-chart-axis-x">{x_labels}</div>'
        '</div></div></section>'
    )
    slot.markdown(markup, unsafe_allow_html=True)


def _render_impact(run: dict | None, *, slot, historical: bool = False) -> None:
    values = impact_values(run["summary"] if run is not None else None)
    rows = []
    for key, label, decimals in (("f1", "Δ F1-score", 4),
                                  ("recall_pp", "Δ Recall (p.p.)", 2),
                                  ("fn", "Δ Falsos neg.", 0)):
        value = values[key]
        display = "—" if value is None else f"{value:+.{decimals}f}".replace(".", ",").replace("-", "−")
        rows.append(f'<div class="churn-metric"><dt>{label}</dt><dd>{display}</dd></div>')
    title = "Diferenças entre modelos"
    slot.markdown(
        f'<section class="n3-impact" aria-label="{title}"><div class="churn-section-top"><h3>{title}</h3>'
        + _info_tooltip("differences")
        + '</div>'
        + _historical_note(historical)
        + f'<dl class="churn-metrics">{"".join(rows)}</dl>'
        '<div class="n3-impact-divider" aria-hidden="true"></div>'
        '<a class="n3-workspace-link" href="#n3-workspace-metrics" data-n3-prediction-tab="Métricas">Ver métricas completas'
        + carbon_icon("chevron--down") + '</a></section>',
        unsafe_allow_html=True,
    )


def _render_technical(run: dict | None, *, slot, historical: bool = False,
                      link_metrics: bool = False) -> None:
    data = run["summary"] if run is not None else None
    folds = GeneticConfig().cv_folds
    test_count = f'{data["test_count"]:,}'.replace(",", ".") if data is not None else "—"
    sections = []
    for index, (title, rows) in enumerate(metric_sections(data)):
        group = ("test", "cv", "matrix")[index]
        lines = "".join(
            f'<tr><th scope="row">{escape(label)}</th><td>{escape(base)}</td><td>{escape(genetic)}</td></tr>'
            for label, base, genetic in rows
        )
        note = (f'<p class="n3-metrics-note">Fitness: F1 médio em {folds} folds estratificados, '
                'com penalização pelo número de características.</p>') if title == "Validação cruzada" else ""
        heading = "" if index == 0 else f'<h4 class="n3-metrics-section">{title}</h4>'
        header_class = "" if index == 0 else ' class="n3-metrics-hidden-head"'
        header_labels = (title if index == 0 else "Indicador", "Referência", "Seleção genética")
        headers = "".join(
            f'<th scope="col">{escape(label)}</th>' if index == 0 else
            f'<th scope="col"><span class="n3-metrics-sr-only">{escape(label)}</span></th>'
            for label in header_labels
        )
        sections.append(
            f'<section class="n3-metrics-group n3-metrics-{group}">{heading}'
            f'<table class="n3-metrics-table" aria-label="{title}">'
            '<colgroup><col><col class="n3-metric-base"><col class="n3-metric-gen"></colgroup>'
            f'<thead{header_class}><tr>{headers}</tr></thead>'
            f'<tbody>{lines}</tbody></table>{note}</section>'
        )
    summary = "Aguardando avaliação completa."
    if data is not None:
        delta = impact_values(data)
        reduction = f'{data["reduction_pct"]:.1f}'.replace(".", ",")
        recall = f'{delta["recall_pp"]:+.2f}'.replace(".", ",")
        fn = delta["fn"]
        fn_text = (f"{fn} cancelamentos adicionais não identificados" if fn > 0 else
                   f"{abs(fn)} cancelamentos não identificados a menos" if fn < 0 else
                   "Sem diferença de cancelamentos não identificados")
        summary = (f'−{reduction}% de características ({data["baseline_count"]} → {data["genetic_count"]}) '
                   f'· {recall} p.p. de recall · {fn_text}.')
    title = "Avaliação dos modelos"
    support = (f"Validação cruzada e teste ({test_count} clientes) · Classe positiva: cancelamento"
               if data is not None else "Validação cruzada e teste · Classe positiva: cancelamento")
    divider = '<div class="n3-metrics-divider" aria-hidden="true"></div>'
    slot.markdown(
        f'<section class="n3-metrics" aria-label="{title}"><header class="n3-metrics-header">'
        f'<h3 class="n3-metrics-sr-only">{title}</h3><p>{escape(support)}</p>'
        + _historical_note(historical) + '</header>'
        + divider + divider.join(sections) + divider +
        f'<section class="n3-metrics-summary" aria-label="Síntese"><p>{escape(summary)}</p></section></section>',
        unsafe_allow_html=True,
    )


def _render_methodology() -> None:
    config = GeneticConfig()
    n = len(FEATURE_COLUMNS)
    def percent(value):
        return f"{100 * value:g}".replace(".", ",") + "%"
    stats = (("7.043", "Clientes"), (str(n), "Características originais"),
             ("26,54%", "Cancelamentos"), (str(config.random_state), "Seed"))
    indicators = "".join(f'<div><strong>{value}</strong><span>{label}</span></div>'
                         for value, label in stats)
    pipeline = (
        ("01  ·  Preparação dos dados",
         "Excluir o identificador; imputar valores ausentes pela mediana ou moda, aplicar one-hot e padronizar variáveis numéricas. Ajustar o pré-processamento somente no treino."),
        ("02  ·  Treino e avaliação",
         "Divisão estratificada: 5.634 clientes (80%) para desenvolvimento e 1.409 (20%) para teste. Ambos os modelos usam regressão logística e o mesmo conjunto de teste; cancelamento é a classe positiva."),
        ("03  ·  Seleção genética",
         f"Cromossomos de {n} bits; {config.population_size} indivíduos e {config.generations} gerações. "
         f"Torneio de {config.tournament_size}, cruzamento de um ponto ({percent(config.crossover_rate)}), "
         f"mutação por indivíduo ({percent(config.mutation_rate)}), inversão por bit (1/{n}), "
         f"elitismo de {config.elite_count}. Validação cruzada estratificada com {config.cv_folds} folds."),
    )
    limitations = (
        ("Validação e generalização", "Uma divisão dos dados e uma execução da busca. Outras amostras e seeds podem alterar os resultados. A seleção pode favorecer particularidades dos folds de validação."),
        ("Simplificação e desempenho", "A busca não garante o ótimo global. Reduzir características pode diminuir a capacidade de identificar cancelamentos; avaliar esse compromisso no conjunto de teste."),
        ("Representatividade", "A base contém somente as categorias Female e Male para gênero. Não é possível avaliar o desempenho de grupos ausentes. Excluir gênero do subconjunto não elimina essa limitação."),
        ("Interpretação da previsão", "A probabilidade é uma estimativa do modelo. Associações observadas na base não demonstram causalidade."),
    )
    def cards(items):
        return "".join(
            f'<section class="n3-method-card"><div role="heading" aria-level="4" class="n3-method-card-title">{escape(title)}</div>'
            f'<p>{escape(body)}</p></section>' for title, body in items
        )
    formula = f"Fitness = F1 médio (CV) − {str(config.penalty).replace('.', ',')} × k/{n}"
    st.markdown(
        '<section class="n3-methodology" aria-label="Metodologia">'
        f'<div class="n3-method-stats" aria-label="Indicadores da base de referência original e configuração atual">{indicators}</div>'
        '<div class="n3-method-columns"><section class="n3-method-column n3-method-pipeline">'
        '<div role="heading" aria-level="3" class="n3-method-column-title">Pipeline experimental</div>'
        f'<div class="n3-method-topics">{cards(pipeline)}'
        f'<div class="n3-method-formula"><div class="n3-formula">{escape(formula)}</div>'
        '<div class="n3-method-formula-note">k = número de características selecionadas</div></div></div></section>'
        '<div class="n3-method-divider" aria-hidden="true"></div>'
        '<section class="n3-method-column n3-method-limitations">'
        '<div role="heading" aria-level="3" class="n3-method-column-title">Limitações</div>'
        f'<div class="n3-method-topics">{cards(limitations)}</div></section></div>'
        '<a class="n3-method-source" href="https://www.kaggle.com/datasets/blastchar/telco-customer-churn" target="_blank" rel="noopener noreferrer" '
        'title="Base de referência original; quantidades históricas do estudo.">'
        'Fonte: Telco Customer Churn (Kaggle)' + carbon_icon("launch") + '</a></section>',
        unsafe_allow_html=True,
    )



def _render_idle(slots: dict, *, status: str = "idle") -> None:
    _render_workspace_heading(status, slot=slots["heading"])
    _render_status(status, None, slot=slots["status"])
    _render_prediction_comparison(None, status, slot=slots["comparison"])
    message = ("Execução bloqueada pela validação dos dados."
               if status == "invalid" else
               "Não foi possível concluir a execução." if status == "error" else
               "Aguardando início da execução.")
    _render_logs([], slots, message=message, status=status)
    _render_downloads([], slots, enabled=False)
    _render_chromosome(None, status, slot=slots["chromosome"])
    _history_chart([], slot=slots["chart"])
    _render_metrics(None, slots)


def _render_finished_run(run: dict, slots: dict) -> None:
    status = view_state(running=False, customer=_current_customer(),
                        last_success=run, attempt=None)
    historical = status != "complete"
    _render_workspace_heading(status, slot=slots["heading"])
    _render_prediction_comparison(run, status, slot=slots["comparison"])
    _render_status(status, run, slot=slots["status"])
    notice = ""
    if historical:
        notice = ("[VALIDAÇÃO] Dados inválidos. Nenhuma nova execução iniciada."
                  if status == "invalid" else "[ESTADO] Dados alterados. Execução anterior.")
    _render_logs(run["events"], slots, historical=historical, message=notice, status=status)
    _render_chromosome(run["chromosome"], status, slot=slots["chromosome"],
                       customer=run["customer"], historical=historical)
    _history_chart(run["history"], slot=slots["chart"], historical=historical)
    _render_metrics(run, slots, historical=historical)
    _render_downloads(run["events"], slots, enabled=not st.session_state.get("prediction_running", False))


def _execute_full_workflow(customer: dict, slots: dict) -> None:
    """Execução completa ao clicar em Calcular previsão; não altera arquivos salvos."""
    _render_workspace_heading("running", slot=slots["heading"])
    config = GeneticConfig()
    attempt = new_attempt(customer)
    st.session_state["workflow_attempt"] = attempt
    events = attempt["events"]
    history = attempt["history"]
    _render_prediction_comparison(None, "running", slot=slots["comparison"])
    _render_status("running", attempt, slot=slots["status"], phase="Preparando os dados")
    _render_chromosome(None, "running", slot=slots["chromosome"])
    _history_chart([], slot=slots["chart"])
    _render_metrics(None, slots)
    _render_downloads([], slots, enabled=False)

    def log(message: str) -> None:
        events.append(message)
        _render_logs(events, slots)

    current_phase = "Preparando os dados"

    def update_status() -> None:
        _render_status("running", attempt, slot=slots["status"], phase=current_phase)

    def phase(label: str, message: str) -> None:
        nonlocal current_phase
        current_phase = label
        update_status()
        log(message)

    def on_evaluation(record: dict[str, object]) -> None:
        record_evaluation(attempt, record)
        update_status()
        if record["etapa"] == "inicio":
            chromosome = tuple(int(bit) for bit in record["cromossomo"])
            _render_chromosome(
                chromosome,
                "running",
                slot=slots["chromosome"], customer=attempt["customer"],
            )
        log(format_evaluation_line(record))

    def on_generation(record: dict[str, int | float]) -> None:
        record_generation(attempt, record)
        update_status()
        log("[GERAÇÃO] " + format_generation_line(record))
        _history_chart(history, slot=slots["chart"])

    try:
        log("[EXECUÇÃO] Processamento iniciado.")
        phase("Preparando os dados", "[DADOS] Lendo o conjunto Telco Customer Churn")
        dataset = load_dataset(DATASET)
        x_dev, x_test, y_dev, y_test = split_dataset(
            dataset, random_state=config.random_state,
        )
        log(f"[DIVISÃO] {len(dataset)} clientes · {len(x_dev)} desenvolvimento · "
            f"{len(x_test)} teste reservado")
        phase("Validando a referência",
              f"[CV] Regressão logística · {config.cv_folds} folds")
        baseline_cv = evaluate_cv(x_dev, y_dev, n_splits=config.cv_folds,
                                  random_state=config.random_state)
        log(f"[CV] F1 médio de referência: {baseline_cv['f1']['media']:.4f}")
        phase("Buscando subconjuntos de características",
              f"[AG] {config.population_size} indivíduos · "
              f"{config.generations} gerações · {len(FEATURE_COLUMNS)} genes")
        start_search(attempt, perf_counter())
        update_status()
        genetic_result = select_features(
            x_dev, y_dev, config, on_generation=on_generation,
            on_evaluation=on_evaluation,
        )
        finish_search(attempt, genetic_result.elapsed_seconds)
        attempt["chromosome"] = genetic_result.chromosome
        attempt["evaluated_subsets"] = genetic_result.evaluated_subsets
        phase("Treinando os classificadores",
              "[TREINO] Ajustando os modelos com os dados de desenvolvimento")
        baseline = build_classifier()
        selected = build_classifier(genetic_result.selected_features)
        baseline.fit(x_dev, y_dev)
        selected.fit(x_dev, y_dev)
        phase("Avaliando no conjunto reservado",
              f"[TESTE] Calculando métricas nos mesmos {len(x_test)} casos reservados")
        base_metrics = evaluate_test(baseline, x_test, y_test)
        genetic_metrics = evaluate_test(selected, x_test, y_test)
        phase("Calculando a previsão",
              "[PREVISÃO] Aplicando os dois modelos treinados ao cliente informado")
        predictions = {
            "baseline": predict_customer(baseline, customer),
            "genetico": predict_customer(selected, customer),
        }
        log(f"[FIM] Referência F1={base_metrics['f1']:.4f} · "
            f"Genético F1={genetic_metrics['f1']:.4f} · "
            f"{genetic_result.evaluated_subsets} subconjuntos distintos")
        summary = {
            "baseline": base_metrics,
            "genetico": genetic_metrics,
            "baseline_cv_f1": baseline_cv["f1"]["media"],
            "genetic_cv_f1": genetic_result.best_cv_f1,
            "baseline_count": len(FEATURE_COLUMNS),
            "genetic_count": len(genetic_result.selected_features),
            "test_count": len(x_test),
            "reduction_pct": 100 * (len(FEATURE_COLUMNS) - len(genetic_result.selected_features))
                             / len(FEATURE_COLUMNS),
        }
        run = {
            "customer": customer,
            "predictions": predictions,
            "summary": summary,
            "history": history,
            "chromosome": genetic_result.chromosome,
            "events": events,
            "evaluated_subsets": genetic_result.evaluated_subsets,
            "elapsed_seconds": genetic_result.elapsed_seconds,
        }
    except Exception:
        fail_attempt(attempt, perf_counter())
        message = ("CSV não encontrado em data/raw/. Adicione o arquivo e tente novamente."
                   if not DATASET.is_file() else
                   "Não foi possível concluir a execução. Verifique os dados e tente novamente.")
        st.session_state["prediction_error"] = message
        events.append("[ERRO] " + message)
        # O rerun de main renderiza a falha e habilita o log parcial.
        # Não registrar novamente os widgets da tentativa em andamento.
        return

    attempt["phase"] = "complete"
    st.session_state["workflow_run"] = run
    st.session_state["prediction_error"] = None
    # main libera o Cliente e solicita um rerun. Os downloads desabilitados
    # já foram registrados neste ciclo; a conclusão é renderizada no próximo.


def _render_failed_attempt(attempt: dict, slots: dict) -> None:
    _render_workspace_heading("error", slot=slots["heading"])
    _render_prediction_comparison(None, "error", slot=slots["comparison"])
    _render_status("error", attempt, slot=slots["status"])
    _render_logs(attempt["events"], slots, status="error")
    _render_chromosome(attempt["chromosome"], "error", slot=slots["chromosome"],
                       customer=attempt["customer"])
    _history_chart(attempt["history"], slot=slots["chart"])
    _render_metrics(None, slots)
    _render_downloads(attempt["events"], slots,
                      enabled=not st.session_state.get("prediction_running", False))


def _request_prediction() -> None:
    """Widget callback: executado antes do rerun, permitindo renderizar Calculando..."""
    if st.session_state.get("prediction_running"):
        return
    st.session_state["prediction_requested"] = True
    st.session_state["prediction_running"] = True
    st.session_state["prediction_error"] = None


def _prediction_button_label() -> str:
    """Única origem da legenda do botão conforme o estado da execução."""
    if st.session_state.get("prediction_running", False):
        return "Calculando"
    attempt = st.session_state.get("workflow_attempt")
    if attempt is not None and attempt["phase"] == "failed":
        return "Tentar novamente"
    if st.session_state.get("workflow_run") is not None:
        return "Recalcular previsão"
    return "Calcular previsão"


def _render_client_panel() -> bool:
    st.markdown('<div class="churn-panel-heading" role="heading" aria-level="2">Cliente</div>',
                unsafe_allow_html=True)
    with st.container(key="dashboard-client-fields", border=False):
        # Ações superiores: botões circulares representam exemplos independentes.
        with st.container(key="dashboard-profile-picker", border=False):
            st.markdown('<div class="churn-profile-label">Perfil de exemplo</div>',
                        unsafe_allow_html=True)
            a, b = st.columns([0.70, 0.30], gap=None, vertical_alignment="center", wrap=False)
            with a:
                with st.container(key="dashboard-profile-choices", border=False):
                    names = tuple(st.session_state["example_profiles"])
                    slots = st.columns(
                        len(names) + int(len(names) < MAX_EXAMPLES), gap=None, wrap=False,
                    )
                    for index, name in enumerate(names):
                        with slots[index]:
                            st.button(
                                str(index + 1), key=f"select_example_{index + 1}",
                                help=f"Selecionar {name}",
                                type="primary" if name == st.session_state["profile_choice"]
                                else "secondary",
                                on_click=_select_example, args=(name,),
                                use_container_width=True,
                            )
                    if len(names) < MAX_EXAMPLES:
                        with slots[-1]:
                            st.button(
                                "+", key="create_example", help="Criar exemplo a partir do cliente atual",
                                type="secondary", on_click=_create_example,
                                use_container_width=True,
                            )
            with b:
                with st.container(key="dashboard-profile-actions", border=False):
                    restore, delete = st.columns(2, gap=None, wrap=False)
                    with restore:
                        with st.container(key="dashboard-restore-action", border=False):
                            st.button(
                                "Restaurar perfil", icon=":material/history:",
                                help="Restaurar os dados do exemplo selecionado.",
                                key="restore_profile", type="tertiary",
                                disabled=_is_profile_pristine(),
                                on_click=_reset_profile, use_container_width=True,
                            )
                    with delete:
                        with st.container(key="dashboard-delete-action", border=False):
                            st.button(
                                "Excluir perfil", icon=":material/delete_outline:",
                                help="Excluir o exemplo selecionado (exemplos 1 e 2 protegidos).",
                                key="delete_profile", type="tertiary",
                                disabled=not can_delete_example(
                                    st.session_state["example_profiles"],
                                    st.session_state["profile_choice"],
                                ),
                                on_click=_delete_active_example,
                                use_container_width=True,
                            )
        with st.container(key="dashboard-quick-fields", border=False):
            a, b = st.columns(QUICK_FIELD_COLUMNS, gap="small", wrap=False)
            with a:
                with st.container(key="dashboard-tenure-control", border=False):
                    months = render_tenure_control(
                        st, value=int(st.session_state["field_tenure"]),
                        revision=st.session_state["tenure_revision"],
                        on_change=_on_tenure_component_change,
                    )
                    if months != st.session_state["field_tenure"]:
                        st.session_state["field_tenure"] = months
                        _remember_field("tenure")
            with b:
                _select_field("Contract")
            a, b = st.columns(QUICK_FIELD_COLUMNS, gap="small", wrap=False)
            with a:
                _select_field("InternetService")
            with b:
                _ensure_widget_field("MonthlyCharges")
                st.number_input(LABELS["MonthlyCharges"], min_value=0.0, step=1.0,
                                format="%.2f", key="field_MonthlyCharges",
                                on_change=_remember_field, args=("MonthlyCharges",))
        _render_client_details()
    with st.container(key="dashboard-client-footer", border=False):
        errors = _validation_errors()
        _render_client_feedback(errors)
        st.button(
            _prediction_button_label(), key="run_prediction",
            type="primary", use_container_width=True,
            disabled=bool(errors) or st.session_state.get("prediction_running", False),
            on_click=_request_prediction,
        )
    return bool(st.session_state.get("prediction_requested", False))


PREDICTION_TABS = ("Painel", "Terminal", "Métricas", "Metodologia")


def _workspace_slots() -> dict:
    """Uma navegação nativa; todos os conteúdos recebem a mesma execução.

    Trocar aba não solicita rerun, inclusive durante a busca síncrona.
    """
    heading = st.empty()
    with st.container(key="dashboard-prediction-tabs", border=False):
        panel, terminal, metrics, methodology = st.tabs(
            list(PREDICTION_TABS), key="dashboard_prediction_active_tab",
            on_change="ignore",
        )
        with panel:
            with st.container(key="dashboard-prediction-panel", border=False):
                status_slot = st.empty()
                comparison = st.empty()
                with st.container(key="dashboard-analysis-section", border=False):
                    chart = st.empty()
                with st.container(key="dashboard-selection-section", border=False):
                    chromosome = st.empty()
                    technical = st.empty()
                    with st.container(key="dashboard-monitor-section", border=False):
                        with st.container(key="dashboard-monitor-header", border=False):
                            st.markdown('<div class="churn-monitor-title">Monitor</div>', unsafe_allow_html=True)
                            log = st.empty()
                        console = st.empty()
        with terminal:
            with st.container(key="dashboard-terminal-section", border=False):
                with st.container(key="dashboard-terminal-card", border=False):
                    with st.container(key="dashboard-terminal-header", border=False):
                        st.markdown('<div class="n3-terminal-heading"><span class="n3-terminal-title">Saída do Python</span><span class="n3-terminal-readonly">Somente leitura</span></div>', unsafe_allow_html=True)
                        terminal_download = st.empty()
                    terminal_log = st.empty()
                terminal_footer = st.empty()
        with metrics:
            metrics_slot = st.empty()
        with methodology:
            _render_methodology()
    return {
        "heading": heading, "comparison": comparison, "chart": chart,
        "chromosome": chromosome, "technical": technical, "status": status_slot,
        "console": console, "log": log,
        "terminal": terminal_log, "terminal_download": terminal_download, "terminal_footer": terminal_footer,
        "metrics": metrics_slot,
    }


def main() -> None:
    _ensure_examples()
    if "form_initialized" not in st.session_state:
        name = st.session_state.get("profile_choice", next(iter(PROFILE_FILES)))
        if name not in st.session_state["example_profiles"]:
            name = next(iter(PROFILE_FILES))
        _apply_profile(name, preserve_previous=False)
        st.session_state["form_initialized"] = True
    elif "customer_values" not in st.session_state:
        # Recupera o exemplo ativo, inclusive depois de remount de sessão.
        _apply_profile(st.session_state["profile_choice"], preserve_previous=False)

    st.session_state.setdefault("tenure_revision", 1)

    with st.container(key="dashboard-shell", border=False):
        client_col, workspace_col = st.columns([0.30, 0.70], gap="small", wrap=True)
        with client_col:
            with st.container(key="dashboard-client", border=True):
                _render_client_panel()
        # O callback antecede o rerun e é a fonte da solicitação.
        requested = bool(st.session_state.pop("prediction_requested", False))
        with workspace_col:
            with st.container(key="dashboard-workspace", border=True):
                slots = _workspace_slots()
                if requested:
                    st.session_state["workflow_attempt"] = None
                    customer = _current_customer()
                    try:
                        if customer is None:
                            st.session_state["prediction_error"] = (
                                "Dados do cliente inválidos. Revise os campos."
                            )
                            previous = st.session_state.get("workflow_run")
                            if previous is not None:
                                _render_finished_run(previous, slots)
                            else:
                                _render_idle(slots, status="invalid")
                        else:
                            _execute_full_workflow(customer, slots)
                    finally:
                        st.session_state["prediction_running"] = False
                    # Atualiza a legenda depois de concluir sem executar o modelo novamente.
                    st.rerun()
                elif _current_customer() is None:
                    previous = st.session_state.get("workflow_run")
                    if previous is not None:
                        _render_finished_run(previous, slots)
                    else:
                        _render_idle(slots, status="invalid")
                elif (st.session_state.get("workflow_attempt") is not None
                      and st.session_state["workflow_attempt"]["phase"] == "failed"):
                    _render_failed_attempt(st.session_state["workflow_attempt"], slots)
                elif st.session_state.get("workflow_run") is not None:
                    _render_finished_run(st.session_state["workflow_run"], slots)
                elif st.session_state.get("prediction_error"):
                    _render_idle(slots, status="error")
                    slots["technical"].error(st.session_state["prediction_error"])
                else:
                    _render_idle(slots)

        # Componente JS sem interface, dentro do shell e fora da grade fixa.
        # Não acrescenta altura ao documento nem desloca campos ou rodapé.
        mount_client_scroll_cues(st)


if __name__ == "__main__":
    main()
