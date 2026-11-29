import {test,expect} from '@playwright/test';
import {openClient, client, action, tabs, measure, near, screenshot, ensureNoException} from './client.helpers.mjs';

for (const size of [{width:1440,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]) {
  test('PR-R01 geometria final e acesso às quatro abas '+size.width, async({page},info)=>{
    await openClient(page,size);
    const workspace=page.locator('.st-key-dashboard-workspace');
    const c=await measure(client(page)), w=await measure(workspace);
    near(c.left,12,'margem externa',2);
    if(size.width>=1024){
      near(c.width,366,'Cliente desktop',2);
      near(w.left-c.right,12,'intervalo horizontal',2);
      near(c.height,size.height-24,'altura desktop',2);
    }else{
      near(w.top-c.bottom,12,'intervalo vertical',2);
      if(size.width<700)near(c.height,Math.min(744,size.height-24),'altura Cliente',2);
    }
    const nav=workspace.getByRole('tab');
    await expect(nav).toHaveCount(4);
    await expect(action(page)).toBeEnabled();
    await screenshot(page,info,'PR-R01-cliente-'+size.width);
    for(const name of ['Painel','Terminal','Métricas','Metodologia']){
      await workspace.getByRole('tab',{name,exact:true}).click();
      const content=workspace.getByRole('tabpanel',{name,exact:true});
      await expect(content).toBeVisible();
      expect(await content.evaluate(el=>el.scrollWidth-el.clientWidth),'overflow de '+name).toBeLessThanOrEqual(2);
      expect(await page.locator('[data-testid="stMain"]').evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(2);
      if(size.width<1024){
        const first=content.locator(
          name==='Painel'?'.n3-status':name==='Terminal'?'.n3-terminal-log':name==='Métricas'?'.n3-metrics-header':'.n3-method-stats'
        );
        await first.scrollIntoViewIfNeeded();
      }
      await screenshot(page,info,'PR-R01-'+name+'-'+size.width);
    }
    await ensureNoException(page);
  });
}

test('PR-R02 limiares preservam valores e seleção das abas',async({page})=>{
  await openClient(page,{width:1366,height:768});
  const workspace=page.locator('.st-key-dashboard-workspace');
  await tabs(page).getByRole('tab',{name:'Conta',exact:true}).click();
  await workspace.getByRole('tab',{name:'Metodologia',exact:true}).click();
  const value=await page.locator('input[aria-label="Cobrança mensal"]').inputValue();
  for(const width of [1365,1024,1023,700,699,390,389,320,1366]){
    await page.setViewportSize({width,height:720});
    await expect(workspace.getByRole('tab',{name:'Metodologia'})).toHaveAttribute('aria-selected','true');
    await expect(tabs(page).getByRole('tab',{name:'Conta'})).toHaveAttribute('aria-selected','true');
    await expect(page.locator('input[aria-label="Cobrança mensal"]')).toHaveValue(value);
    const c=await measure(client(page)),w=await measure(workspace);
    if(width>=1024)near(w.left-c.right,12,'desktop '+width,2);
    else near(w.top-c.bottom,12,'empilhado '+width,2);
    expect(await page.locator('[data-testid="stMain"]').evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(2);
  }
  await ensureNoException(page);
});


// I7.12 — limites exatos das composições. Verificar a última ação de
// cada aba, inclusive quando a rolagem vertical é necessária.
const tailByTab = {
  Painel: '.st-key-dashboard-monitor-section .churn-console-lines',
  Terminal: '.n3-terminal-format',
  'Métricas': '.n3-metrics-summary',
  Metodologia: '.n3-method-source',
};
for(const width of [389,390,699,700,1023,1024,1365,1366]){
  test('I712 limites responsivos e acesso ao conteúdo '+width,async({page},info)=>{
    await openClient(page,{width,height:720});
    const workspace=page.locator('.st-key-dashboard-workspace');
    const main=page.locator('[data-testid="stMain"]');
    const c=await measure(client(page)),w=await measure(workspace);
    if(width>=1024)near(w.left-c.right,12,'intervalo horizontal',2);
    else near(w.top-c.bottom,12,'intervalo vertical',2);
    for(const [name,selector] of Object.entries(tailByTab)){
      await workspace.getByRole('tab',{name,exact:true}).click();
      const panel=workspace.getByRole('tabpanel',{name,exact:true});
      const tail=panel.locator(selector);
      await tail.scrollIntoViewIfNeeded();
      await expect(tail).toBeInViewport({ratio:0.99});
      const geometry=await panel.evaluate((el,selector)=>{
        const last=el.querySelector(selector).getBoundingClientRect();
        const nodes=[];
        for(let n=el;n;n=n.parentElement){
          const r=n.getBoundingClientRect(),s=getComputedStyle(n);
          nodes.push({name:n.dataset.testid||n.className.toString().slice(0,100),
            top:r.top,bottom:r.bottom,left:r.left,right:r.right,
            overflowX:s.overflowX,overflowY:s.overflowY,
            horizontal:n.scrollWidth-n.clientWidth,
            vertical:n.scrollHeight-n.clientHeight});
        }
        return {tail:{left:last.left,right:last.right,top:last.top,bottom:last.bottom},nodes};
      },selector);
      await info.attach('I712-limite-'+width+'-'+name,{body:JSON.stringify(geometry,null,2),contentType:'application/json'});
      expect(await panel.evaluate(el=>el.scrollWidth-el.clientWidth),'overflow lateral '+name).toBeLessThanOrEqual(2);
      expect(await main.evaluate(el=>el.scrollWidth-el.clientWidth),'overflow lateral da página').toBeLessThanOrEqual(2);
      await screenshot(page,info,'I712-limite-'+width+'-'+name);
    }
    await action(page).scrollIntoViewIfNeeded();
    await expect(action(page)).toBeInViewport({ratio:0.99});
    await expect(action(page)).toHaveText('Calcular previsão');
    await ensureNoException(page);
  });
}

test('I712 resultado real preservado em redimensionamento e navegação',async({page},info)=>{
  test.slow();
  await openClient(page,{width:1536,height:720});
  const workspace=page.locator('.st-key-dashboard-workspace');
  const state=page.locator('.churn-workspace-heading');
  await action(page).click();
  await expect(state).toHaveAttribute('data-run-state','complete',{timeout:120000});
  const probabilities=page.locator('.churn-prediction-value');
  await expect(probabilities).toHaveText(['82,04%','76,66%']);
  const genes=await page.locator('.churn-bit').allTextContents();
  const time=await page.locator('.n3-status-time').textContent();
  const selectTab=name=>workspace.getByRole('tab',{name,exact:true}).click();
  await selectTab('Terminal');
  const log=await page.locator('.n3-terminal-log').textContent();
  expect(log).toContain('[FIM]');
  await selectTab('Métricas');
  const values=await page.locator('.n3-metrics-table tbody td').allTextContents();
  expect(values).toHaveLength(20);
  await tabs(page).getByRole('tab',{name:'Conta',exact:true}).click();
  const monthly=page.locator('input[aria-label="Cobrança mensal"]');
  const amount=await monthly.inputValue();
  for(const size of [{width:1024,height:768},{width:700,height:900},{width:390,height:844},{width:320,height:720},{width:1366,height:768},{width:1536,height:720}]){
    await page.setViewportSize(size);
    await expect(state).toHaveAttribute('data-run-state','complete');
    await expect(workspace.getByRole('tab',{name:'Métricas',exact:true})).toHaveAttribute('aria-selected','true');
    await expect(tabs(page).getByRole('tab',{name:'Conta',exact:true})).toHaveAttribute('aria-selected','true');
    await expect(monthly).toHaveValue(amount);
    await expect(page.locator('.n3-metrics-table tbody td')).toHaveText(values);
    await selectTab('Painel');
    await expect(probabilities).toHaveText(['82,04%','76,66%']);
    await expect(page.locator('.churn-bit')).toHaveText(genes);
    await expect(page.locator('.n3-status-time')).toHaveText(time);
    await expect(page.locator('.n3-status .n3-subset-count')).toHaveText('121');
    await page.locator('.n3-status').scrollIntoViewIfNeeded();
    await screenshot(page,info,'I712-real-'+size.width);
    await selectTab('Terminal');
    await expect(page.locator('.n3-terminal-log')).toHaveText(log);
    await selectTab('Métricas');
    await expect(state).toHaveAttribute('data-run-state','complete');
    await expect(action(page)).toHaveText('Recalcular previsão');
  }
  await ensureNoException(page);
});
