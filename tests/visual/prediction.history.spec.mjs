import {test,expect} from '@playwright/test';
import {openClient,action,replaceMonths,measure,near,ensureNoException} from './client.helpers.mjs';

const sizes=[
  {width:1920,height:930},{width:1440,height:900},{width:1536,height:740},
  {width:1536,height:720},{width:1366,height:768},{width:1366,height:767},
  {width:1366,height:720},{width:1366,height:700},{width:1366,height:650},
  {width:1280,height:720},{width:1024,height:768},{width:768,height:900},
  {width:390,height:844},{width:320,height:720},
];
const captureSizes=new Set(['1920x930','1366x720','1366x700','1024x768','390x844','320x720']);
function separated(a,b,label){
  expect(a.right<=b.left+.5||b.right<=a.left+.5||a.bottom<=b.top+.5||b.bottom<=a.top+.5,label).toBeTruthy();
}
function contained(inner,outer,label){
  expect(inner.left,label+' esquerda').toBeGreaterThanOrEqual(outer.left-.5);
  expect(inner.right,label+' direita').toBeLessThanOrEqual(outer.right+.5);
  expect(inner.top,label+' topo').toBeGreaterThanOrEqual(outer.top-.5);
  expect(inner.bottom,label+' base').toBeLessThanOrEqual(outer.bottom+.5);
}
async function noteStyle(note){
  await expect(note).toBeVisible();
  await expect(note).toHaveCSS('font-size','12px');
  await expect(note).toHaveCSS('font-weight','400');
  await expect(note).toHaveCSS('line-height','16px');
  await expect(note).toHaveCSS('color','rgb(183, 183, 183)');
  expect(await note.evaluate(el=>getComputedStyle(el).fontFamily)).toContain('Familjen Grotesk');
}
async function attach(locator,info,name){
  await info.attach(name,{body:await locator.screenshot({animations:'disabled'}),contentType:'image/png'});
}
test('I8.3 histórico real: hierarquia, geometria responsiva e recuperação do snapshot',async({page},info)=>{
  test.slow();
  await openClient(page,{width:1366,height:768});
  const tabs=page.locator('.st-key-dashboard-prediction-tabs');
  const panel=tabs.getByRole('tabpanel',{name:'Painel',exact:true});
  const metrics=tabs.getByRole('tabpanel',{name:'Métricas',exact:true});
  await expect(panel.locator('.n3-history-note')).toHaveCount(0);
  await action(page).click();
  await expect(page.locator('.churn-workspace-heading')).toHaveAttribute('data-run-state','complete',{timeout:120000});
  await expect(panel.locator('.n3-history-note')).toHaveCount(0);
  await tabs.getByRole('tab',{name:'Métricas',exact:true}).click();
  const values=await metrics.locator('tbody td').allTextContents();
  expect(values).toHaveLength(20);
  expect(values.slice(0,2)).toEqual(['0,6040','0,5869']);
  await expect(metrics.locator('.n3-history-note')).toHaveCount(0);
  await replaceMonths(page,4);
  await expect(page.locator('.churn-workspace-heading')).toHaveAttribute('data-run-state','stale');
  const evidence=[];
  for(const size of sizes){
    const suffix=size.width+'x'+size.height;
    await page.setViewportSize(size);
    await tabs.getByRole('tab',{name:'Painel',exact:true}).click();
    await page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));});
    await expect(panel.locator('.n3-history-note')).toHaveCount(3);
    const record={viewport:suffix,cards:[]};
    for(const [selector,title,body] of [
      ['.churn-chromosome','Cromossomo selecionado','.churn-bits'],
      ['.n3-impact','Diferenças entre modelos','.churn-metrics'],
      ['.churn-chart','Desempenho por geração','.churn-chart-plot'],
    ]){
      const card=panel.locator(selector),heading=card.locator('h3'),note=card.locator('.n3-history-note');
      await card.scrollIntoViewIfNeeded();
      await expect(heading).toHaveText(title);
      await noteStyle(note);
      await expect(heading).toHaveCSS('font-weight','600');
      const r=await measure(card),n=await measure(note),t=await measure(heading),b=await measure(card.locator(body));
      contained(n,r,selector+' nota');
      separated(n,t,selector+' título');
      separated(n,b,selector+' conteúdo');
      near(n.height,16,selector+' altura nota',1);
      if(selector==='.churn-chart'){
        const legend=await measure(card.locator('.n3-chart-legend'));
        separated(n,legend,'nota e legenda');
        if(size.width>=1366){
          await expect(note.locator('.n3-history-full')).toBeVisible();
          await expect(note.locator('.n3-history-short')).toBeHidden();
          expect(n.right).toBeLessThanOrEqual(legend.left-.5);
        }else{
          await expect(note.locator('.n3-history-short')).toBeVisible();
          await expect(note.locator('.n3-history-short')).toHaveText('Histórico');
          near(r.right-n.right,21,'nota direita compacta',1);
        }
        await expect(card.locator('.churn-chart-axis-y span')).toHaveText(['0,62','0,59','0,56']);
        await expect(card.locator('.n3-chart-point')).toHaveCount(15);
      }else{
        await expect(note).toHaveText('Execução anterior');
        const header=await measure(card.locator('.churn-section-top'));
        const trigger=await measure(card.locator('.n3-info-trigger'));
        separated(n,trigger,'nota e informação');
        expect(n.top).toBeGreaterThanOrEqual(header.bottom-.5);
        expect(n.bottom).toBeLessThanOrEqual(b.top+.5);
        near(r.right-n.right,20,'nota direita inferior',1);
      }
      record.cards.push({selector,card:r,note:n,title:t,body:b});
      if(captureSizes.has(suffix))await attach(card,info,'I83-'+selector.slice(1)+'-'+suffix);
    }
    await tabs.getByRole('tab',{name:'Métricas',exact:true}).click();
    const root=metrics.locator('.n3-metrics'),header=root.locator('.n3-metrics-header'),
      support=header.locator('p'),note=header.locator('.n3-history-note');
    await expect(header.locator('h3')).toHaveText('Avaliação dos modelos');
    await expect(header.locator('h3')).toHaveClass('n3-metrics-sr-only');
    await expect(support).toHaveText('Validação cruzada e teste (1.409 clientes) · Classe positiva: cancelamento');
    await expect(note).toHaveText('Execução anterior');
    await noteStyle(note);
    await expect(root.locator('tbody td')).toHaveText(values);
    await header.scrollIntoViewIfNeeded();
    const hr=await measure(header),nr=await measure(note),sr=await measure(support);
    contained(nr,hr,'nota de métricas');
    separated(nr,sr,'nota e suporte de métricas');
    near(hr.right-nr.right,0,'nota de métricas à direita',1);
    if(size.width<=699)expect(nr.top).toBeGreaterThanOrEqual(sr.bottom);
    if(size.width>=1366&&size.height>=700){
      expect(await metrics.evaluate(el=>el.scrollHeight-el.clientHeight),'rolagem residual de métricas históricas '+suffix).toBeLessThanOrEqual(1);
      await expect(root.locator('.n3-metrics-summary')).toBeInViewport({ratio:1});
    }
    record.metrics={header:hr,note:nr,support:sr};
    evidence.push(record);
    if(captureSizes.has(suffix))await attach(header,info,'I83-metricas-'+suffix);
    await ensureNoException(page);
  }
  await info.attach('I83-geometria-historico',{body:JSON.stringify(evidence,null,2),contentType:'application/json'});
  await page.setViewportSize({width:1366,height:768});
  await replaceMonths(page,3);
  await expect(page.locator('.churn-workspace-heading')).toHaveAttribute('data-run-state','complete');
  await expect(metrics.locator('.n3-history-note')).toHaveCount(0);
  await expect(metrics.locator('tbody td')).toHaveText(values);
  await tabs.getByRole('tab',{name:'Painel',exact:true}).click();
  await expect(panel.locator('.n3-history-note')).toHaveCount(0);
  await expect(panel.locator('.churn-prediction-value')).toHaveText(['82,04%','76,66%']);
  await ensureNoException(page);
});
