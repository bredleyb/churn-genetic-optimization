import {test,expect} from '@playwright/test';
import {openClient,action,profileCircles,screenshot,ensureNoException} from './client.helpers.mjs';

async function noOverlap(page){
  const bounds=await page.evaluate(()=>{
    const selectors=['.n3-status','.churn-comparison','.churn-chart','.st-key-dashboard-selection-section'];
    return selectors.map(selector=>{
      const node=document.querySelector(selector), r=node.getBoundingClientRect();
      return {selector,top:r.top,bottom:r.bottom};
    });
  });
  for(let i=1;i<bounds.length;i++){
    expect(bounds[i].top-bounds[i-1].bottom,bounds[i-1].selector+' → '+bounds[i].selector).toBeGreaterThanOrEqual(4);
  }
}
for(const width of [1366,1024,390,320]){
  test('PR-G01 cartões sem sobreposição '+width,async({page})=>{
    await openClient(page,{width,height:768});
    await noOverlap(page);
    await ensureNoException(page);
  });
}
test('PR-G02 segundo exemplo real: permanência, métricas e terminal',async({page},info)=>{
  test.slow();
  await openClient(page,{width:1366,height:768});
  await profileCircles(page).nth(1).click();
  await expect(page.getByRole('textbox',{name:'Tempo como cliente'})).not.toHaveValue('3');
  await action(page).click();
  await expect(page.locator('.churn-workspace-heading')).toHaveAttribute('data-run-state','complete',{timeout:120000});
  await expect(action(page)).toBeEnabled();
  await expect(page.locator('.n3-status-title')).toHaveText('Permanência prevista');
  await expect(page.locator('.n3-status-identity')).toHaveCSS('color','rgb(95, 226, 154)');
  await expect(page.locator('.n3-status-reduction')).toHaveText('−52,6%');
  await expect(page.locator('.churn-prediction-value')).toHaveText(['0,37%','0,71%']);
  await expect(page.locator('.n3-risk-fill.is-positive')).toHaveCount(2);
  for(const value of await page.locator('.churn-prediction-value').all()){
    await expect(value).toHaveCSS('color','rgb(95, 226, 154)');
    await expect(value).toHaveCSS('font-size','36px');
    await expect(value.locator('.n3-prob-suffix')).toHaveCSS('font-size','24px');
  }
  await noOverlap(page);
  await screenshot(page,info,'PR-G02-permanencia-1366');
  const workspace=page.locator('.st-key-dashboard-workspace');
  for(const name of ['Métricas','Terminal','Metodologia']){
    await workspace.getByRole('tab',{name,exact:true}).click();
    await expect(workspace.getByRole('tabpanel',{name,exact:true})).toBeVisible();
    await screenshot(page,info,'PR-G02-'+name+'-1366');
  }
  await workspace.getByRole('tab',{name:'Painel',exact:true}).click();
  await page.setViewportSize({width:390,height:844});
  await page.locator('.n3-status').scrollIntoViewIfNeeded();
  await noOverlap(page);
  await screenshot(page,info,'PR-G02-permanencia-390-status');
  await page.locator('.churn-comparison').scrollIntoViewIfNeeded();
  await screenshot(page,info,'PR-G02-permanencia-390-modelos');
  await page.locator('.n3-impact').scrollIntoViewIfNeeded();
  await screenshot(page,info,'PR-G02-permanencia-390-impacto');
  await ensureNoException(page);
});


// I7.13: a caixa geométrica não basta se um ancestral recortar a borda.
for(const size of [{width:1366,height:768},{width:1536,height:720},{width:1920,height:930}]){
  test('I713 contornos inferiores integralmente visíveis '+size.width+'x'+size.height,async({page},info)=>{
    await openClient(page,size);
    const panel=page.locator('.st-key-dashboard-workspace').getByRole('tabpanel',{name:'Painel',exact:true});
    const cards=panel.locator('.churn-chromosome,.n3-impact,.st-key-dashboard-monitor-section');
    const evidence=await cards.evaluateAll(nodes=>nodes.map(el=>{
      const r=el.getBoundingClientRect(),clips=[];
      for(let n=el.parentElement;n&&n.closest('.st-key-dashboard-workspace');n=n.parentElement){
        const b=n.getBoundingClientRect(),s=getComputedStyle(n);
        if(['hidden','auto','scroll','clip'].includes(s.overflowY)&&b.height>0)clips.push({name:n.dataset.testid||n.className.toString(),bottom:b.bottom});
      }
      return {name:el.className.toString(),bottom:r.bottom,clips};
    }));
    await info.attach('I713-contornos-'+size.width+'x'+size.height,{body:JSON.stringify(evidence,null,2),contentType:'application/json'});
    await screenshot(page,info,'I713-painel-'+size.width+'x'+size.height);
    expect(evidence).toHaveLength(3);
    for(const card of evidence){
      for(const clip of card.clips)expect(card.bottom,card.name+' recortado por '+clip.name).toBeLessThanOrEqual(clip.bottom+0.1);
      expect(card.bottom).toBeLessThanOrEqual(size.height-24+0.1);
    }
    await expect(panel).toBeVisible();
    expect(await panel.evaluate(el=>el.scrollHeight-el.clientHeight)).toBeLessThanOrEqual(1);
    await ensureNoException(page);
  });
}
