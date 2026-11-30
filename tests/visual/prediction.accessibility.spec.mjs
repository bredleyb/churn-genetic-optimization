import {test,expect} from '@playwright/test';
import {openClient, screenshot, ensureNoException} from './client.helpers.mjs';

for (const width of [1366,1024,390,320]) {
  test('PR-A01 tooltip informativo com teclado, clique e limites '+width, async({page},info)=>{
    await openClient(page,{width,height:768});
    const trigger=page.getByRole('button',{name:'Informações: Modelo de referência',exact:true});
    await trigger.scrollIntoViewIfNeeded({timeout:10000});
    await trigger.focus({timeout:10000});
    const tip=page.getByRole('tooltip');
    await expect(tip).toBeVisible();
    await expect(tip).toContainText('Probabilidades a partir de 50% indicam previsão de cancelamento.');
    const box=await tip.boundingBox();
    expect(box.x).toBeGreaterThanOrEqual(7);
    expect(box.x+box.width).toBeLessThanOrEqual(width-7);
    expect(box.y).toBeGreaterThanOrEqual(7);
    expect(box.y+box.height).toBeLessThanOrEqual(761);
    await expect(trigger).toHaveAttribute('aria-describedby','n3-workspace-tooltip');
    await screenshot(page,info,'PR-A01-tooltip-'+width);
    await page.keyboard.press('Escape');
    await expect(tip).toBeHidden();
    await expect(trigger).toBeFocused();
    await trigger.click({timeout:10000});
    await expect(tip).toBeVisible();
    await trigger.click({timeout:10000});
    await expect(tip).toBeHidden();
    await expect(page.locator('.churn-bit[data-n3-tip]')).toHaveCount(0);
    await ensureNoException(page);
  });
}

test('PR-A02 toque abre e fecha tooltip informativo',async({browser})=>{
  const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});
  const page=await context.newPage();
  try {
    await openClient(page,{width:390,height:844});
    const trigger=page.getByRole('button',{name:'Informações: Modelo com seleção genética',exact:true});
    await trigger.tap({timeout:10000});
    await expect(page.getByRole('tooltip')).toBeVisible();
    await trigger.tap({timeout:10000});
    await expect(page.getByRole('tooltip')).toBeHidden();
    await ensureNoException(page);
  } finally { await context.close(); }
});


for (const width of [1366,1024,390,320]) {
  test('I711 tooltip resumo: geometria, hover e saída '+width,async({page},info)=>{
    await openClient(page,{width,height:768});
    const trigger=page.getByRole('button',{name:'Informações: Diferenças entre modelos',exact:true});
    await trigger.scrollIntoViewIfNeeded({timeout:10000});
    await trigger.hover({timeout:10000});
    const tip=page.getByRole('tooltip');
    await expect(tip).toBeVisible();
    await expect(tip).toHaveCSS('width',width<390?'256px':'270px');
    await expect(tip).toContainText('subtraindo os resultados da referência dos resultados da seleção genética.');
    await expect(tip.locator('strong')).toHaveCSS('font-size','14px');
    await expect(tip.locator('p')).toHaveCount(3);
    await expect(tip.locator('p').first()).toHaveCSS('line-height','16px');
    const [b,a]=await Promise.all([tip.boundingBox(),trigger.boundingBox()]);
    expect(b.x).toBeGreaterThanOrEqual(7);
    expect(b.x+b.width).toBeLessThanOrEqual(width-7);
    expect(b.y).toBeGreaterThanOrEqual(7);
    expect(b.y+b.height).toBeLessThanOrEqual(761);
    if(a.y>=b.height+14) {
      await expect(tip).toHaveAttribute('data-placement','above');
      expect(Math.abs(a.y-b.y-b.height-6)).toBeLessThanOrEqual(1);
    }
    await tip.hover();
    await page.waitForTimeout(250);
    await expect(tip).toBeVisible();
    await screenshot(page,info,'I711-impacto-'+width);
    await page.mouse.move(1,1);
    await expect(tip).toBeHidden();
    await expect(trigger).not.toHaveAttribute('aria-describedby','n3-workspace-tooltip');
    await trigger.focus({timeout:10000});
    await expect(tip).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(tip).toBeHidden();
    await expect(trigger).toBeFocused();
    await expect(page.locator('#n3-workspace-tooltip')).toHaveCount(1);
    await ensureNoException(page);
  });
}


test('I711 tooltip fecha quando o alvo sai da área visível',async({page},info)=>{
  await openClient(page,{width:1024,height:768});
  const panel=page.locator('.st-key-dashboard-prediction-tabs').getByRole('tabpanel',{name:'Painel',exact:true});
  const trigger=panel.getByRole('button',{name:'Informações: Modelo de referência',exact:true});
  await trigger.scrollIntoViewIfNeeded({timeout:10000});
  await trigger.click({timeout:10000});
  const tip=page.getByRole('tooltip');
  await expect(tip).toBeVisible();
  // Rolar o elemento final pela cadeia de scrollports efetivos, em vez
  // de presumir que o tabpanel é o nó que efetivamente rola.
  const monitor=panel.locator('.st-key-dashboard-monitor-section');
  await monitor.scrollIntoViewIfNeeded();
  await expect(monitor).toBeInViewport({ratio:0.8});
  await expect(trigger).not.toBeInViewport();
  await expect(tip).toBeHidden();
  await expect(trigger).not.toHaveAttribute('aria-describedby','n3-workspace-tooltip');
  await trigger.scrollIntoViewIfNeeded({timeout:10000});
  await trigger.click({timeout:10000});
  await expect(tip).toBeVisible();
  await screenshot(page,info,'I711-tooltip-restaurado');
  await page.locator('.st-key-dashboard-prediction-tabs').getByRole('tab',{name:'Terminal',exact:true}).click();
  await expect(tip).toBeHidden();
  await ensureNoException(page);
});


// I8.4 — contrato textual literal do Figma, não derivado do HTML do aplicativo.
const infoCases = [
  {
    "title": "Modelo de referência",
    "paragraphs": [
      "Regressão logística treinada com todas as 19 características disponíveis.",
      "Serve como referência para avaliar o desempenho do modelo com seleção genética.",
      "Probabilidades a partir de 50% indicam previsão de cancelamento."
    ],
    "normal": 308
  },
  {
    "title": "Modelo com seleção genética",
    "paragraphs": [
      "Regressão logística treinada com as características selecionadas pelo algoritmo genético.",
      "Busca equilibrar desempenho preditivo e redução da quantidade de características utilizadas.",
      "Probabilidades a partir de 50% indicam previsão de cancelamento."
    ],
    "normal": 308
  },
  {
    "title": "Cromossomos",
    "paragraphs": [
      "Cada cromossomo representa uma combinação de características candidatas ao treinamento do modelo.",
      "Cada um dos 19 genes indica inclusão (1) ou exclusão (0). Travessões indicam que ainda não há candidato disponível.",
      "Durante a busca, são exibidos os candidatos em avaliação. Ao final, permanece aquele com o maior fitness encontrado."
    ],
    "normal": 270
  },
  {
    "title": "Diferenças entre modelos",
    "paragraphs": [
      "Compara o desempenho dos dois modelos no mesmo conjunto de teste, subtraindo os resultados da referência dos resultados da seleção genética.",
      "F1-score: equilíbrio entre precisão e recall.\nRecall: proporção dos cancelamentos corretamente identificados.\nFalsos negativos: cancelamentos que o modelo deixou de identificar.",
      "Valores maiores de F1-score e recall e menores de falsos negativos são desejáveis."
    ],
    "normal": 270
  }
];
for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:900},{width:390,height:844},{width:320,height:720}]){
  test('I84 quatro tooltips informativos '+size.width,async({page},info)=>{
    await openClient(page,size);
    const tip=page.getByRole('tooltip');
    const evidence=[];
    const triggers=page.locator('.n3-info-trigger');
    await expect(triggers).toHaveCount(4,{timeout:10000});
    for(const item of infoCases){
      const trigger=page.getByRole('button',{name:'Informações: '+item.title,exact:true});
      await expect(trigger).toHaveCount(1,{timeout:10000});
      expect(await trigger.getAttribute('data-n3-tip-body')).toBe(item.paragraphs.join('\n\n'));
      await trigger.scrollIntoViewIfNeeded({timeout:10000});
      await trigger.focus({timeout:10000});
      await expect(tip).toBeVisible();
      await expect(tip.locator('strong')).toHaveText(item.title);
      await expect(tip.locator('.n3-tooltip-body p')).toHaveCount(3);
      expect(await tip.locator('.n3-tooltip-body p').allTextContents()).toEqual(item.paragraphs);
      await expect(tip).toHaveCSS('width',(size.width<390?256:item.normal)+'px');
      await expect(tip).toHaveCSS('border-radius','5px');
      await expect(tip.locator('strong')).toHaveCSS('font-size','14px');
      await expect(tip.locator('strong')).toHaveCSS('font-weight','600');
      await expect(tip.locator('strong')).toHaveCSS('line-height','18px');
      for(const p of await tip.locator('p').all()){
        await expect(p).toHaveCSS('font-size','12px');
        await expect(p).toHaveCSS('font-weight','400');
        await expect(p).toHaveCSS('line-height','16px');
      }
      const geometry=await tip.evaluate(el=>{
        const rect=n=>{const r=n.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
        return {box:rect(el),title:rect(el.querySelector('strong')),paragraphs:[...el.querySelectorAll('p')].map(rect),
          overflow:el.scrollHeight-el.clientHeight,font:getComputedStyle(el).fontFamily};
      });
      const {box,title,paragraphs}=geometry;
      expect(box.left).toBeGreaterThanOrEqual(7);
      expect(box.right).toBeLessThanOrEqual(size.width-7);
      expect(box.top).toBeGreaterThanOrEqual(7);
      expect(box.bottom).toBeLessThanOrEqual(size.height-7);
      expect(geometry.overflow).toBeLessThanOrEqual(1);
      expect(geometry.font).toContain('Familjen Grotesk');
      expect(title.left-box.left).toBeCloseTo(12,0);
      expect(title.top-box.top).toBeCloseTo(10,0);
      expect(paragraphs[0].top-title.bottom).toBeCloseTo(4,0);
      for(let i=1;i<paragraphs.length;i++)expect(paragraphs[i].top-paragraphs[i-1].bottom).toBeCloseTo(16,0);
      expect(box.bottom-paragraphs.at(-1).bottom).toBeCloseTo(10,0);
      await expect(trigger).toHaveAttribute('aria-describedby','n3-workspace-tooltip');
      await info.attach('I84-'+item.title+'-'+size.width,{body:await tip.screenshot({animations:'disabled'}),contentType:'image/png'});
      evidence.push({title:item.title,...geometry});
      await page.keyboard.press('Escape');
      await expect(tip).toBeHidden();
      await expect(trigger).not.toHaveAttribute('aria-describedby','n3-workspace-tooltip');
    }
    await info.attach('I84-geometria-'+size.width,{body:JSON.stringify(evidence,null,2),contentType:'application/json'});
    await ensureNoException(page);
  });
}
