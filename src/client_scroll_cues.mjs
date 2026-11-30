/**
 * Intensidade independente das duas sombras. Nenhum overflow significa
 * nenhuma sombra; a transição completa ocorre em até 56 px em cada ponta.
 */
export function scrollCueStrengths(scrollTop, clientHeight, scrollHeight, rampPixels = 56) {
  const limit = Math.max(0, scrollHeight - clientHeight);
  if (limit <= 1) return { top: 0, bottom: 0 };
  const position = Math.max(0, Math.min(limit, scrollTop));
  const ramp = Math.max(1, Math.min(rampPixels, limit / 2));
  return {
    top: Math.min(1, position / ramp),
    bottom: Math.min(1, (limit - position) / ramp),
  };
}

/** Estado visual do botão, obtido da legenda oficial de st.button. */
export function predictionButtonState(label, disabled = false) {
  const text = String(label ?? "").trim();
  if (text === "Calculando" || text === "Calculando...") return "running";
  if (disabled) return "unavailable";
  if (text === "Recalcular previsão") return "complete";
  if (text === "Tentar novamente") return "retry";
  return "idle";
}

/**
 * Acesso ao DOM principal é documentado para components v2: o componente
 * JS-only é montado fora da grade fixa e não envia eventos ao Python.
 */
export default function () {
  const abort = new AbortController();
  const resizes = new ResizeObserver(schedule);
  let mutations = null;
  let panel = null;
  let scrolling = null;
  let frame = 0;
  let locatorFrame = 0;
  let actionButton = null;
  let actionState = null;
  let suppressHover = false;
  let activeNumberStepper = null;
  let lastPointerPosition = null;
  // Consulta a geometria real: durante o estado inert, :hover pode
  // desaparecer temporariamente, mesmo com o ponteiro sobre o botão.
  const pointerInsideButton = (button, x, y) => {
    if (!button) return false;
    const rect = button.getBoundingClientRect();
    return x >= rect.left && x < rect.right && y >= rect.top && y < rect.bottom;
  };
  const pointerOverAction = button => lastPointerPosition
    ? pointerInsideButton(button, lastPointerPosition.x, lastPointerPosition.y)
    : Boolean(button?.matches(":hover"));
  // A solicitação persiste entre remontagens do componente durante reruns.
  const busyKey = Symbol.for("n3.client.interactionLock");
  const busy = window[busyKey] ??= {
    pending: false, observedRunning: false, startHeading: null, panel: null,
  };
  const heading = () => document.querySelector(".churn-workspace-heading");
  const lockPanel = locked => {
    const next = document.querySelector(".st-key-dashboard-client");
    if (busy.panel && busy.panel !== next) {
      busy.panel.inert = false;
      busy.panel.removeAttribute("data-n3-interaction-locked");
      busy.panel.removeAttribute("aria-busy");
    }
    busy.panel = next;
    if (!next) return;
    if (locked) {
      next.dataset.n3InteractionLocked = "true";
      next.setAttribute("aria-busy", "true");
      next.inert = true;
    } else if (next.inert || next.hasAttribute("data-n3-interaction-locked")) {
      next.inert = false;
      next.removeAttribute("data-n3-interaction-locked");
      next.removeAttribute("aria-busy");
    }
  };
  const syncInteractionLock = state => {
    const currentHeading = heading();
    const phase = currentHeading?.dataset.runState;
    if (state === "running" || phase === "running") {
      busy.pending = true;
      busy.observedRunning = true;
    } else if (busy.pending) {
      // Antes da primeira resposta do servidor, o botão anterior continua
      // presente: não liberar o overlay ao observar esse estado transitório.
      const completed = busy.observedRunning && (
        state === "complete" || phase === "complete" ||
        phase === "stale" || phase === "error" || phase === "invalid"
      );
      const earlyError = !busy.observedRunning &&
        currentHeading !== busy.startHeading && (phase === "error" || phase === "invalid");
      if (completed || earlyError) {
        busy.pending = false;
        busy.observedRunning = false;
        busy.startHeading = null;
      }
    }
    lockPanel(busy.pending);
  };
  // O listener em document recebe o click DEPOIS do React, evitando que
  // inert suprima o próprio clique que solicita a execução ao Streamlit.
  const onPredictionClick = event => {
    const button = event.target instanceof Element ? event.target.closest(
      '.st-key-dashboard-client-footer [data-testid="stButton"] button'
    ) : null;
    if (!button || button.disabled) return;
    const state = predictionButtonState(button.textContent, false);
    if (state !== "idle" && state !== "complete" && state !== "retry") return;
    busy.pending = true;
    busy.observedRunning = false;
    busy.startHeading = heading();
    lockPanel(true);
  };

  // Hover dos steppers nativos: usar movimento real do ponteiro elimina
  // :hover que o React pode reatribuir ao irmão depois de uma atualização.
  const setNumberStepperHover = next => {
    if (next === activeNumberStepper) return;
    activeNumberStepper?.removeAttribute("data-n3-pointer-hover");
    activeNumberStepper = next;
    if (next && !next.disabled) next.dataset.n3PointerHover = "true";
  };
  const numberStepperAt = target => target instanceof Element
    ? target.closest('.st-key-dashboard-client [data-testid="stNumberInput"] button')
    : null;
  const onNumberPointerMove = event => {
    if (event.pointerType === "touch") return;
    lastPointerPosition = {x: event.clientX, y: event.clientY};
    setNumberStepperHover(numberStepperAt(event.target));
  };
  // O pointerdown sempre descarrega o estado, mesmo que o React mantenha
  // o cursor sobre o componente ou substitua o botão antes do pointerup.
  const onNumberPointerDown = () => setNumberStepperHover(null);


  // Ao concluir a execução, o cursor pode continuar sobre o botão e manter
  // :hover ativo. Só habilitar novamente o hover após sair da área clicável.
  const onActionLeave = event => {
    // Ao tirar inert, o navegador pode emitir pointerleave sem deslocamento.
    // Só reativar o hover quando o ponteiro realmente sair do retângulo.
    if (pointerInsideButton(actionButton, event.clientX, event.clientY)) return;
    suppressHover = false;
    if (actionButton) actionButton.dataset.n3HoverReady = "true";
  };
  const syncPredictionButton = () => {
    const next = document.querySelector(
      '.st-key-dashboard-client-footer [data-testid="stButton"] button'
    );
    const changedElement = next !== actionButton;
    if (changedElement) {
      actionButton?.removeEventListener("pointerleave", onActionLeave);
      actionButton = next;
      next?.addEventListener("pointerleave", onActionLeave, { signal: abort.signal });
    }
    if (!next) {
      syncInteractionLock(null);
      return;
    }
    const state = predictionButtonState(next.textContent, next.disabled);
    syncInteractionLock(state);
    if (state !== actionState) {
      if (state === "running") {
        suppressHover = false;
      } else if (state === "complete" && pointerOverAction(next)) {
        suppressHover = true;
      } else if (actionState === "running" && pointerOverAction(next)) {
        suppressHover = true;
      }
      actionState = state;
    } else if (changedElement && state === "complete" && pointerOverAction(next)) {
      suppressHover = true;
    }
    if (next.dataset.n3PredictionState !== state) {
      next.dataset.n3PredictionState = state;
    }
    const ready = !suppressHover && state !== "running" ? "true" : "false";
    if (next.dataset.n3HoverReady !== ready) next.dataset.n3HoverReady = ready;
  };

  // Os erros vêm da validação Python, inclusive quando a aba está oculta.
  // Nenhum evento de edição é sintetizado; o foco só muda por ação explícita.
  const markedFields = new Map();
  const findErrorField = label => {
    const client = document.querySelector(".st-key-dashboard-client");
    if (!client) return null;
    const locate = root => Array.from(root.querySelectorAll("input[aria-label]"))
      .find(input => input.getAttribute("aria-label") === label);
    let input = locate(client);
    if (!input && label === "Tempo como cliente") {
      const tenure = client.querySelector(".st-key-dashboard-tenure-control");
      for (const host of tenure?.querySelectorAll("*") ?? []) {
        if (host.shadowRoot && (input = locate(host.shadowRoot))) break;
      }
    }
    if (!input) return null;
    const group = input.closest('[data-testid="stSelectbox"],[data-testid="stNumberInput"],.n3-tenure');
    return group ? {input, group} : null;
  };
  const restoreMark = (input, saved) => {
    saved.group.removeAttribute("data-n3-invalid");
    for (const [name, old] of Object.entries(saved.attributes)) {
      if (old === null) input.removeAttribute(name);
      else input.setAttribute(name, old);
    }
    markedFields.delete(input);
  };
  const validationMarkers = () => Array.from(document.querySelectorAll(
    ".n3-client-validation [data-n3-error-label]"
  ));
  const syncValidation = () => {
    const active = new Set();
    for (const marker of validationMarkers()) {
      const field = findErrorField(marker.dataset.n3ErrorLabel);
      if (!field) continue;
      const {input, group} = field;
      active.add(input);
      if (!markedFields.has(input)) {
        markedFields.set(input, {group, attributes: {
          "aria-invalid": input.getAttribute("aria-invalid"),
          "aria-describedby": input.getAttribute("aria-describedby"),
          "aria-description": input.getAttribute("aria-description"),
        }});
      }
      group.dataset.n3Invalid = "true";
      input.setAttribute("aria-invalid", "true");
      const saved = markedFields.get(input);
      if (input.getRootNode() === marker.getRootNode()) {
        const ids = new Set((saved.attributes["aria-describedby"] || "").split(/\s+/).filter(Boolean));
        ids.add(marker.id);
        input.setAttribute("aria-describedby", Array.from(ids).join(" "));
      } else {
        input.setAttribute("aria-description", marker.textContent);
      }
    }
    for (const [input, saved] of markedFields) {
      if (!active.has(input)) restoreMark(input, saved);
    }
  };
  const jumpKey = Symbol.for("n3.client.validationJump");
  const jump = window[jumpKey] ??= {label: null, tab: null, expires: 0};
  const focusInvalidField = () => {
    if (!jump.label) return;
    if (Date.now() > jump.expires) {
      jump.label = null;
      return;
    }
    const client = document.querySelector(".st-key-dashboard-client");
    if (!client || client.inert) return;
    if (jump.tab) {
      const tab = Array.from(client.querySelectorAll('[role="tab"]'))
        .find(item => item.textContent.trim() === jump.tab);
      if (!tab || tab.getAttribute("aria-selected") !== "true") return;
    }
    const field = findErrorField(jump.label);
    if (!field || !field.input.getClientRects().length) return;
    jump.label = null;
    field.group.scrollIntoView({block: "nearest", inline: "nearest", behavior: "instant"});
    // Controles dependentes desabilitados não podem receber foco.
    const focus = field.input.disabled
      ? client.querySelector('[role="tab"][aria-selected="true"]') : field.input;
    focus?.focus({preventScroll: true});
  };
  const onValidationClick = event => {
    const link = event.target instanceof Element
      ? event.target.closest("a.n3-validation-jump") : null;
    if (!link) return;
    event.preventDefault();
    const marker = validationMarkers()[0];
    if (!marker) return;
    jump.label = marker.dataset.n3ErrorLabel;
    jump.tab = marker.dataset.n3ErrorTab;
    jump.expires = Date.now() + 5000;
    const client = document.querySelector(".st-key-dashboard-client");
    if (jump.tab) {
      const tab = Array.from(client?.querySelectorAll('[role="tab"]') ?? [])
        .find(item => item.textContent.trim() === jump.tab);
      if (tab && tab.getAttribute("aria-selected") !== "true") tab.click();
    }
    queueBind();
  };

  // A seleção de Previsão fica no navegador: navegação não interrompe
  // o processamento síncrono. Preservar a aba se o Streamlit remontar o DOM.
  const predictionTabKey = Symbol.for("n3.prediction.activeTab");
  const predictionTabs = () => Array.from(document.querySelectorAll(
    '.st-key-dashboard-prediction-tabs [role="tab"]'
  ));
  let predictionTabList = null;
  const rememberPredictionTab = () => {
    const selected = predictionTabs().find(tab => tab.getAttribute("aria-selected") === "true");
    if (selected) window[predictionTabKey] = selected.textContent.trim();
  };
  const syncPredictionTab = () => {
    const tabs = predictionTabs();
    if (!tabs.length) return;
    const list = tabs[0].closest('[role="tablist"]');
    if (predictionTabList !== list) {
      predictionTabList = list;
      const wanted = tabs.find(tab => tab.textContent.trim() === window[predictionTabKey]);
      if (wanted && wanted.getAttribute("aria-selected") !== "true") wanted.click();
      else rememberPredictionTab();
    } else rememberPredictionTab();
  };
  const onWorkspaceNavigation = event => {
    const link = event.target instanceof Element
      ? event.target.closest("[data-n3-prediction-tab]") : null;
    if (!link) return;
    event.preventDefault();
    const target = predictionTabs().find(tab => tab.textContent.trim() === link.dataset.n3PredictionTab);
    if (target) { window[predictionTabKey] = target.textContent.trim(); target.click(); target.focus(); }
  };

  // Estado de leitura independente por console. Não mexer na posição
  // de abas ocultas; restaurar quando voltarem a ter área visível.
  const logKey = Symbol.for("n3.log.reading");
  const freshReading = () => ({element:null,count:0,top:0,follow:true,intentUntil:0});
  const reading = window[logKey] ??= {
    terminal: freshReading(), monitor: freshReading(), phase: null,
  };
  const logSelectors = {terminal:".n3-terminal-log", monitor:".churn-console-lines"};
  const logVisible = el => Boolean(el?.getClientRects().length && el.clientHeight);
  const logKind = target => {
    if (!(target instanceof Element)) return null;
    for (const [kind, selector] of Object.entries(logSelectors)) {
      if (target.closest(selector)) return kind;
    }
    return null;
  };
  const logAtEdge = (kind, el) => kind === "terminal"
    ? el.scrollHeight - el.clientHeight - el.scrollTop <= 4
    : el.scrollTop <= 4;

  // Alterações de layout, scroll anchoring e atualizações do React também
  // emitem scroll. Somente uma interação de leitura altera a intenção.
  let dragLog = null;
  const onLogIntent = event => {
    const kind = logKind(event.target);
    if (!kind) return;
    if (event.type === "keydown" &&
        !["ArrowUp","ArrowDown","PageUp","PageDown","Home","End"," "].includes(event.key)) return;
    if (event.type === "pointerdown") dragLog = kind;
    reading[kind].intentUntil = performance.now() + 700;
  };
  const onLogDrag = () => {
    if (dragLog) reading[dragLog].intentUntil = performance.now() + 700;
  };
  const stopLogDrag = () => { dragLog = null; };
  const onLogScroll = event => {
    const el = event.target, kind = logKind(el);
    if (!kind || !logVisible(el)) return;
    const state = reading[kind];
    // Um evento atrasado de uma versão anterior do DOM não é leitura manual.
    if (el !== state.element || Number(el.dataset.n3LogCount || 0) !== state.count) return;
    if (performance.now() <= (state.intentUntil || 0)) {
      state.top = el.scrollTop;
      state.follow = logAtEdge(kind, el);
    } else if (state.follow && !logAtEdge(kind, el)) {
      queueBind();
    }
  };
  const syncLogs = () => {
    const phase = heading()?.dataset.runState;
    if (phase === "running" && reading.phase !== "running") {
      reading.terminal = freshReading();
      reading.monitor = freshReading();
    }
    reading.phase = phase;
    for (const [kind, selector] of Object.entries(logSelectors)) {
      const el = document.querySelector(selector);
      if (!logVisible(el)) continue;
      const state = reading[kind];
      const count = Number(el.dataset.n3LogCount || 0);
      if (count < state.count) {
        state.top = 0; state.follow = true; state.intentUntil = 0;
      }
      const updated = el !== state.element || count !== state.count;
      state.element = el;
      state.count = count;
      // A altura pode estabilizar depois da mutação observada; reaplicar o
      // acompanhamento quando necessário, inclusive após mostrar uma aba.
      if (state.follow && (updated || performance.now() > (state.intentUntil || 0))) {
        if (!logAtEdge(kind, el)) el.scrollTop = kind === "terminal" ? el.scrollHeight : 0;
      } else if (updated) {
        el.scrollTop = state.top;
      }
      state.top = el.scrollTop;
    }
  };

  // Um único tooltip portado para body, com texto fornecido pelo Python.
  const tip = document.createElement("div");
  tip.id = "n3-workspace-tooltip";
  tip.className = "n3-tooltip";
  tip.setAttribute("role", "tooltip");
  tip.hidden = true;
  const tipTitle = document.createElement("strong");
  const tipBody = document.createElement("div");
  tipBody.className = "n3-tooltip-body";
  tip.append(tipTitle, tipBody);
  let renderedBody = null, renderedKind = null, renderedFields = null;
  document.body.append(tip);
  let tipAnchor = null, tipTimer = 0, tipPinned = false, tipMode = "";
  // O Chromium calcula interseções considerando o containing block real,
  // scrollports e recortes efetivos; wrappers de layout não são sempre clips.
  const tipVisibility = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.target === tipAnchor && !entry.isIntersecting) {
        closeTip();
        break;
      }
    }
  }, {threshold:0});
  const findTip = target => target instanceof Element ? target.closest("[data-n3-tip]") : null;
  const cancelTipClose = () => { if (tipTimer) clearTimeout(tipTimer); tipTimer = 0; };
  const closeTip = () => {
    cancelTipClose();
    if (tipAnchor) {
      tipVisibility.unobserve(tipAnchor);
      tipAnchor.removeAttribute("data-n3-tip-open");
      const ids = (tipAnchor.getAttribute("aria-describedby") || "").split(/\s+/).filter(x => x && x !== tip.id);
      if (ids.length) tipAnchor.setAttribute("aria-describedby", ids.join(" "));
      else tipAnchor.removeAttribute("aria-describedby");
    }
    tipAnchor = null;
    tipPinned = false;
    tipMode = "";
    tip.hidden = true;
  };
  const refreshTip = () => {
    if (!tipAnchor) return;
    tip.dataset.kind = tipAnchor.dataset.n3Tip;
    tip.dataset.variant = tipAnchor.closest(".churn-chromosome,.n3-impact") ? "summary" : "default";
    const title = tipAnchor.dataset.n3TipTitle || "", body = tipAnchor.dataset.n3TipBody || "";
    // Evitar mutation loop ao reposicionar durante os reruns.
    if (tipTitle.textContent !== title) tipTitle.textContent = title;
    const fields = tipAnchor.dataset.n3TipFields || "";
    if (renderedBody !== body || renderedKind !== tip.dataset.kind || renderedFields !== fields) {
      let pairs = null;
      if (tip.dataset.kind === "analytic" && fields) {
        try {
          const parsed = JSON.parse(fields);
          if (Array.isArray(parsed) && parsed.every(p => Array.isArray(p) && p.length === 2 && p.every(v => typeof v === "string"))) pairs = parsed;
        } catch { /* Fallback textual acessível. */ }
      }
      if (pairs) {
        tipBody.replaceChildren(...pairs.flatMap(([label, value]) => {
          const l = document.createElement("p"), v = document.createElement("p");
          l.className = "n3-tip-label"; v.className = "n3-tip-value";
          l.textContent = label; v.textContent = value;
          return [l, v];
        }));
      } else {
        const paragraphs = tip.dataset.kind === "info" ? body.split("\n\n") : [body];
        tipBody.replaceChildren(...paragraphs.map(text => {
          const p = document.createElement("p");
          p.textContent = text;
          return p;
        }));
      }
      renderedBody = body;
      renderedKind = tip.dataset.kind;
      renderedFields = fields;
    }
  };
  const placeTip = () => {
    if (!tipAnchor) return;
    if (!tipAnchor.isConnected || !tipAnchor.hasAttribute("data-n3-tip") ||
        !tipAnchor.getClientRects().length) { closeTip(); return; }
    const r = tipAnchor.getBoundingClientRect();
    if (r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) {
      closeTip(); return;
    }
    refreshTip();
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const x = Math.max(8, Math.min(innerWidth - w - 8, r.left + (r.width-w)/2));
    const above = r.top-h-6, below = r.bottom+6;
    const preferAbove = !!tipAnchor.closest(".churn-chromosome,.n3-impact");
    const fitsAbove = above >= 8, fitsBelow = below+h <= innerHeight-8;
    const preferred = (preferAbove && fitsAbove) || !fitsBelow && fitsAbove ? above :
      fitsBelow ? below : (r.top > innerHeight-r.bottom ? above : below);
    const y = Math.max(8, Math.min(innerHeight - h - 8, preferred));
    tip.dataset.placement = y+h <= r.top ? "above" : y >= r.bottom ? "below" : "clamped";
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  };
  const openTip = (anchor, mode) => {
    if (!anchor) return;
    cancelTipClose();
    if (tipAnchor !== anchor) {
      closeTip();
      tipAnchor = anchor;
      tipVisibility.observe(anchor);
    }
    tipMode = mode;
    tipPinned = mode === "click";
    refreshTip();
    anchor.setAttribute("data-n3-tip-open","true");
    const ids = new Set((anchor.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean));
    ids.add(tip.id);
    anchor.setAttribute("aria-describedby", Array.from(ids).join(" "));
    tip.hidden = false;
    placeTip();
  };
  const deferTipClose = () => {
    cancelTipClose();
    if (tipPinned || tipMode === "focus") return;
    tipTimer = setTimeout(closeTip, 180);
  };
  const onTipOver = event => {
    if (event.pointerType === "touch") return;
    if (tip.contains(event.target)) { cancelTipClose(); return; }
    const anchor = findTip(event.target);
    if (anchor && anchor !== tipAnchor) openTip(anchor, "hover");
    else if (anchor) cancelTipClose();
  };
  const onTipOut = event => {
    if (!tipAnchor || event.pointerType === "touch") return;
    if (tipAnchor.contains(event.relatedTarget) || tip.contains(event.relatedTarget)) return;
    if (tipAnchor.contains(event.target) || tip.contains(event.target)) deferTipClose();
  };
  const onTipFocus = event => {
    const anchor = findTip(event.target);
    if (anchor && anchor !== tipAnchor) openTip(anchor, "focus");
    else if (anchor && !tipPinned) { tipMode = "focus"; cancelTipClose(); }
    else if (tipAnchor && !tip.contains(event.target)) closeTip();
  };
  const onTipBlur = event => {
    if (tipAnchor && tipAnchor.contains(event.target) && !tipAnchor.contains(event.relatedTarget) && !tip.contains(event.relatedTarget)) closeTip();
  };
  const onTipClick = event => {
    const anchor = findTip(event.target);
    if (anchor) {
      if (tipAnchor === anchor && tipPinned) closeTip();
      else openTip(anchor, "click");
    } else if (tipAnchor && !tip.contains(event.target)) closeTip();
  };
  const onTipKey = event => {
    if (event.key === "Escape" && tipAnchor) { closeTip(); event.preventDefault(); }
    else if (["Enter"," "].includes(event.key)) {
      const anchor = findTip(event.target);
      if (anchor && anchor.tagName.toLowerCase() !== "button") {
        event.preventDefault();
        if (tipAnchor === anchor && tipPinned) closeTip();
        else openTip(anchor,"click");
      }
    }
  };

  const clear = element => {
    element?.style.removeProperty("--n3-client-shadow-top");
    element?.style.removeProperty("--n3-client-shadow-bottom");
  };
  const update = () => {
    frame = 0;
    if (!panel || !scrolling || !scrolling.isConnected) return;
    const { top, bottom } = scrollCueStrengths(
      scrolling.scrollTop, scrolling.clientHeight, scrolling.scrollHeight
    );
    panel.style.setProperty("--n3-client-shadow-top", String(top));
    panel.style.setProperty("--n3-client-shadow-bottom", String(bottom));
  };
  function schedule() {
    if (!frame && !abort.signal.aborted) frame = requestAnimationFrame(update);
  }
  // I8.5-M: Productive Motion (Carbon). O DOM é a fonte de verdade;
  // animar somente mudanças reais, sem atrasar a informação ou criar clones.
  const motionKey = Symbol.for("n3.panel.motion");
  const motion = window[motionKey] ??= {values:new Map(), scanStart:null};
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const motionAnimations = new Set();
  let scan = null, scanAnimation = null;
  const motionEase = "cubic-bezier(0.2, 0, 0.38, 0.9)";
  const cancelMotion = () => {
    for (const animation of motionAnimations) animation.cancel();
    motionAnimations.clear();
    scanAnimation?.cancel();
    scan = null; scanAnimation = null;
  };
  const playMotion = (element, frames, duration, id, startTime = null) => {
    if (!element.animate) return;
    // Uma alteração mais recente substitui a transição do mesmo elemento.
    for (const animation of motionAnimations) {
      if (animation.effect?.target === element) {
        animation.cancel(); motionAnimations.delete(animation);
      }
    }
    const animation = element.animate(frames, {duration, easing:motionEase});
    animation.id = id;
    if (startTime !== null) animation.startTime = startTime;
    motionAnimations.add(animation);
    animation.finished.then(() => motionAnimations.delete(animation),
      () => motionAnimations.delete(animation));
  };
  // Status e gráfico chegam em mensagens distintas do Streamlit. Só
  // coreografar pares reais, preservando os segmentos já observados.
  const syncGenerationMotion = (root, state, enabled) => {
    const progress = root.querySelector(".n3-status-segments");
    const chart = root.querySelector(".churn-chart-svg");
    if (!progress || !chart) return;
    const count = Number(progress.getAttribute("aria-valuenow"));
    const chartCount = Number(chart.dataset.n3GenerationCount);
    const points = Array.from(chart.querySelectorAll(".n3-chart-point"));
    if (!Number.isInteger(count) || count < 0 || count !== chartCount || count !== points.length) return;
    const previous = motion.values.get("generation-pair");
    motion.values.set("generation-pair", {count,state});
    if (!enabled || !previous || count <= previous.count ||
        (state !== "running" && !(state === "complete" && previous.state === "running"))) return;
    const startTime = document.timeline.currentTime;
    const animate = (element,frames,id) => {
      if (element) playMotion(element,frames,240,id,startTime);
    };
    const oldCount = previous.count;
    const segments = Array.from(progress.querySelectorAll("span"));
    for (const segment of segments.slice(oldCount,count)) {
      if (segment.classList.contains("is-done")) {
        animate(segment,[{backgroundColor:"var(--n3-line)"},{backgroundColor:"var(--n3-text)"}],"n3-generation-slot");
      }
    }
    animate(root.querySelector(".n3-status-generations"),[{opacity:.68},{opacity:1}],"n3-generation-number");
    if (count === 1) {
      for (const circle of points[0].querySelectorAll("circle")) {
        animate(circle,[{opacity:0},{opacity:1}],"n3-generation-point");
      }
    } else {
      // A referência view-box usa as coordenadas reais do SVG. O recorte
      // acompanha só a extensão nova, inclusive para a linha tracejada.
      const x = index => Number(points[index].querySelector("circle")?.getAttribute("cx"));
      const from = oldCount ? x(oldCount-1) : 0, to = x(count-1);
      if (!Number.isFinite(from) || !Number.isFinite(to)) return;
      const clip = value => "inset(-20px " + (1000-value-3) + "px -20px -20px) view-box";
      for (const line of chart.querySelectorAll(".churn-chart-line")) {
        animate(line,[{clipPath:clip(from)},{clipPath:clip(to)}],"n3-generation-curve");
      }
    }
  };
  const syncPanelMotion = () => {
    const root = document.querySelector(".st-key-dashboard-prediction-panel");
    if (!root) return;
    const visible = root.getClientRects().length > 0 && !document.hidden;
    if (!visible) {
      motion.values.clear();
      cancelMotion();
      return;
    }
    const enabled = !reduceMotion.matches;
    const state = root.querySelector(".n3-status")?.dataset.n3Status;
    if (state && state !== "running") motion.scanStart = null;
    const nextScan = root.querySelector('.n3-status[data-n3-status="running"] .n3-scan-line');
    if (nextScan && motion.scanStart === null) motion.scanStart = document.timeline.currentTime;
    if (scan !== nextScan || !enabled) {
      scanAnimation?.cancel();
      scan = null; scanAnimation = null;
    }
    if (enabled && nextScan && !scanAnimation && nextScan.animate) {
      scan = nextScan;
      scanAnimation = scan.animate(
        [{transform:"translateY(-10px)"},{transform:"translateY(10px)"}],
        {duration:1200,direction:"alternate",iterations:Infinity,easing:"ease-in-out"}
      );
      scanAnimation.id = "n3-scan";
      if (motion.scanStart !== null) scanAnimation.startTime = motion.scanStart;
    }
    if (!enabled) cancelMotion();
    // Não registrar placeholders temporários enquanto o Streamlit remonta
    // os cartões; só comparar um conjunto de elementos realmente presente.
    if (!state || root.querySelectorAll(".churn-model").length !== 2 ||
        !root.querySelector(".churn-chromosome h3") ||
        root.querySelectorAll(".n3-impact .churn-metric dd").length !== 3) return;
    const previousState = motion.values.get("panel-state");
    motion.values.set("panel-state", state);
    // Contadores de alta frequência, bits candidatos e logs permanecem estáticos.
    syncGenerationMotion(root, state, enabled);
    const selectors = [
      ".n3-status-title", ".n3-status-progress-label",
      ".n3-status-feature-values", ".churn-prediction-value", ".churn-state",
      ".churn-chromosome h3", ".n3-impact .churn-metric dd", ".n3-history-note",
    ];
    for (const selector of selectors) {
      const nodes = Array.from(root.querySelectorAll(selector));
      nodes.forEach((node, index) => {
        const key = selector + ":" + index;
        const value = node.textContent.trim();
        const previous = motion.values.get(key);
        motion.values.set(key, value);
        if (selector === ".n3-status-feature-values") {
          // O número de genes do candidato oscila a cada avaliação. Somente
          // a conclusão de uma execução merece uma transição, mesmo quando
          // o último candidato e o resultado final têm a mesma contagem.
          if (enabled && previousState === "running" && state === "complete") {
            playMotion(node, [{opacity:.68},{opacity:1}], 150, "n3-value");
          }
          return;
        }
        if (enabled && previous !== undefined && previous !== value) {
          playMotion(node, [{opacity:.68},{opacity:1}], 150, "n3-value");
        }
      });
      // Um elemento que aparece após a primeira renderização (nota/alerta)
      // recebe entrada curta; o desaparecimento é imediato.
      const countKey = selector + ":count";
      const previousCount = motion.values.get(countKey);
      if (enabled && previousCount === 0 && nodes.length && (selector === ".churn-state" || selector === ".n3-history-note")) {
        nodes.forEach(node => playMotion(node,[{opacity:.68},{opacity:1}],110,"n3-value"));
      }
      motion.values.set(countKey,nodes.length);
    }
    // A barra representa a probabilidade já calculada. Transformar apenas a
    // pintura, mantendo largura, aria-label e resultado numérico definitivos.
    root.querySelectorAll(".churn-model").forEach((model,index) => {
      const fill = model.querySelector(".n3-risk-fill");
      const key = "risk:"+index, value = fill?.style.width || "";
      const previous = motion.values.get(key);
      motion.values.set(key,value);
      if (enabled && fill && previous !== undefined && previous !== value) {
        playMotion(fill,[{transform:"scaleX(0)",transformOrigin:"left center"},{transform:"scaleX(1)",transformOrigin:"left center"}],240,"n3-risk");
      }
    });
  };
  reduceMotion.addEventListener("change", () => {
    if (reduceMotion.matches) cancelMotion();
    queueBind();
  }, {signal:abort.signal});
  document.addEventListener("visibilitychange",()=>queueBind(),{signal:abort.signal});

  // A abertura pertence ao documento, não a cada rerun. As fontes e os
  // controles reais devem estar prontos antes de liberar a interface.
  const startupKey = Symbol.for("n3.startup");
  const startup = window[startupKey] ??= {started:false};
  const syncStartup = () => {
    const html = document.documentElement;
    if (html.dataset.n3Startup === "ready" || startup.started) return;
    const overlay = document.getElementById("n3-startup");
    const shell = document.querySelector(".st-key-dashboard-shell");
    if (!overlay || !shell) return;
    const ready = () => { html.dataset.n3Startup = "ready"; };
    if (document.querySelector('[data-testid="stException"]') ||
        getComputedStyle(overlay).visibility === "hidden") { ready(); return; }
    const tenure = shell.querySelector(".st-key-dashboard-tenure-control");
    const tenureInput = tenure && Array.from(tenure.querySelectorAll("*")).some(node =>
      node.matches?.(".n3-tenure-field input") ||
      node.shadowRoot?.querySelector(".n3-tenure-field input"));
    const required = [
      ".churn-panel-heading", '.st-key-dashboard-client-footer [data-testid="stButton"] button',
      'input[aria-label="Cobrança mensal"]', ".churn-workspace-heading", ".n3-status",
      ".churn-comparison", ".churn-chart", ".churn-chromosome", ".n3-impact", ".churn-console-lines",
    ];
    if (!tenureInput || required.some(selector => !shell.querySelector(selector)?.getClientRects().length)) return;
    startup.started = true;
    // Limite de segurança para fontes indisponíveis. A folha de estilo
    // tem um fallback independente se o componente JS nem chegar a montar.
    let fontTimeout;
    const fonts = document.fonts ? Promise.allSettled([
      document.fonts.load('400 14px "Familjen Grotesk"'),
      document.fonts.load('400 11px "IBM Plex Mono"'),
      document.fonts.load('400 13px "Cascadia Mono"'),
      document.fonts.ready,
    ]) : Promise.resolve();
    Promise.race([fonts,new Promise(resolve => { fontTimeout = setTimeout(resolve,8000); })])
      .then(() => {
        clearTimeout(fontTimeout);
        requestAnimationFrame(() => requestAnimationFrame(() => {
          if (html.dataset.n3Startup === "ready") return;
          const liveOverlay = document.getElementById("n3-startup");
          if (!liveOverlay || getComputedStyle(liveOverlay).visibility === "hidden" ||
              reduceMotion.matches || document.querySelector('[data-testid="stException"]')) {
            ready(); return;
          }
          const liveShell = document.querySelector(".st-key-dashboard-shell");
          const wasInert = liveShell?.inert;
          if (liveShell) liveShell.inert = true;
          html.dataset.n3Startup = "revealing";
          const finish = () => {
            ready();
            if (liveShell && !wasInert) liveShell.inert = false;
          };
          // A tela bloqueia inclusive o teclado durante a saída.
          // O timer encerra mesmo se transitionend não for emitido.
          setTimeout(finish,240);
        }));
      });
  };

  const bind = () => {
    locatorFrame = 0;
    if (abort.signal.aborted) return;
    syncStartup();
    syncPredictionButton();
    syncPredictionTab();
    syncPanelMotion();
    syncLogs();
    placeTip();
    syncValidation();
    focusInvalidField();
    const nextPanel = document.querySelector(".st-key-dashboard-client");
    const nextScrolling = nextPanel?.querySelector(".st-key-dashboard-client-fields");
    if (nextScrolling === scrolling && nextPanel === panel) {
      schedule();
      return;
    }
    if (scrolling) scrolling.removeEventListener("scroll", schedule);
    resizes.disconnect();
    mutations?.disconnect();
    clear(panel);
    panel = nextPanel;
    scrolling = nextScrolling;
    if (!scrolling) return;
    scrolling.addEventListener("scroll", schedule, { passive: true, signal: abort.signal });
    resizes.observe(scrolling);
    if (scrolling.firstElementChild) resizes.observe(scrolling.firstElementChild);
    mutations = new MutationObserver(schedule);
    mutations.observe(scrolling, {
      childList: true, subtree: true, attributes: true,
      attributeFilter: ["hidden", "class", "style", "aria-selected"],
    });
    schedule();
  };
  const queueBind = () => {
    if (!locatorFrame && !abort.signal.aborted) locatorFrame = requestAnimationFrame(bind);
  };
  // Reruns podem substituir o scroller ou alterar a legenda do mesmo botão.
  // Observar somente nós e conteúdo textual: nossos atributos CSS não geram
  // mutações recursivas nem comunicações com Python.
  const structure = new MutationObserver(queueBind);
  structure.observe(document.body, {
    childList: true, characterData: true, subtree: true,
    attributes: true, attributeFilter: ["disabled", "data-run-state", "aria-selected", "hidden", "data-n3-log-count"],
  });
  document.addEventListener("click", onPredictionClick, { signal: abort.signal });
  document.addEventListener("click", onValidationClick, { signal: abort.signal });
  document.addEventListener("click", onWorkspaceNavigation, { signal: abort.signal });
  document.addEventListener("pointerover", onTipOver, {signal:abort.signal});
  document.addEventListener("pointerout", onTipOut, {signal:abort.signal});
  document.addEventListener("focusin", onTipFocus, {signal:abort.signal});
  document.addEventListener("focusout", onTipBlur, {signal:abort.signal});
  document.addEventListener("click", onTipClick, {signal:abort.signal});
  document.addEventListener("keydown", onTipKey, {signal:abort.signal});
  document.addEventListener("scroll", placeTip, {capture:true,passive:true,signal:abort.signal});
  document.addEventListener("scroll", onLogScroll, {capture:true, passive:true, signal:abort.signal});
  for (const type of ["wheel","touchmove","pointerdown","keydown"]) {
    document.addEventListener(type, onLogIntent, {capture:true,passive:true,signal:abort.signal});
  }
  document.addEventListener("pointermove", onLogDrag, {capture:true,passive:true,signal:abort.signal});
  for (const type of ["pointerup","pointercancel"]) {
    document.addEventListener(type, stopLogDrag, {capture:true,passive:true,signal:abort.signal});
  }
  window.addEventListener("blur", stopLogDrag, {signal:abort.signal});
  window.addEventListener("resize", queueBind, { signal: abort.signal });
  document.addEventListener("pointermove", onNumberPointerMove,
    { capture:true, signal:abort.signal });
  document.addEventListener("pointerdown", onNumberPointerDown,
    { capture:true, signal:abort.signal });
  window.addEventListener("blur", onNumberPointerDown, { signal:abort.signal });
  bind();

  return () => {
    abort.abort();
    if (frame) cancelAnimationFrame(frame);
    if (locatorFrame) cancelAnimationFrame(locatorFrame);
    structure.disconnect();
    cancelMotion();
    closeTip();
    tipVisibility.disconnect();
    tip.remove();
    for (const [input, saved] of markedFields) restoreMark(input, saved);
    setNumberStepperHover(null);
    actionButton?.removeEventListener("pointerleave", onActionLeave);
    mutations?.disconnect();
    resizes.disconnect();
    clear(panel);
  };
}
