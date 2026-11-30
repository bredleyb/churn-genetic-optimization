import {test,expect} from '@playwright/test';
import {openClient,action,replaceMonths,ensureNoException} from './client.helpers.mjs';

test('I85-M scanner e transições reais, rerun e movimento reduzido',async({page},info)=>{
  test.slow();
  await page.addInitScript(()=>{
    window.n3MotionEvidence=[];
    const original=Element.prototype.animate;
    Element.prototype.animate=function(frames,options){
      const a=original.call(this,frames,options);
      if(this.closest('.st-key-dashboard-prediction-panel')){
        const event={selector:this.getAttribute('class'),text:this.textContent,
          state:this.closest('.st-key-dashboard-prediction-panel')?.querySelector('.n3-status')?.dataset.n3Status,
          generation:Number(this.closest('.st-key-dashboard-prediction-panel')?.querySelector('.n3-status-segments')?.getAttribute('aria-valuenow')),
          chartCount:Number(this.closest('.st-key-dashboard-prediction-panel')?.querySelector('.churn-chart-svg')?.dataset.n3GenerationCount),
          slot:this.parentElement?.classList.contains('n3-status-segments')?[...this.parentElement.children].indexOf(this)+1:null,
          frames,options};
        window.n3MotionEvidence.push(event);
        queueMicrotask(()=>{event.id=a.id;event.startTime=a.startTime;});
      }
      return a;
    };
  });
  await openClient(page,{width:1366,height:768});
  const root=page.locator('.st-key-dashboard-prediction-panel');
  const state=page.locator('.churn-workspace-heading');
  const scan=root.locator('.n3-scan-line');
  const title=root.locator('.n3-status-title');
  const evidence=()=>page.evaluate(()=>window.n3MotionEvidence);
  await expect(scan).toHaveCount(0);
  expect(await evidence()).toEqual([]);
  await action(page).click();
  await expect(state).toHaveAttribute('data-run-state','running');
  await expect(scan).toBeVisible();
  await expect.poll(()=>scan.evaluate(el=>el.getAnimations().some(a=>a.id==='n3-scan'&&a.playState==='running'))).toBe(true);
  const first=await scan.evaluate(el=>el.getAnimations().find(a=>a.id==='n3-scan').startTime);
  await page.waitForTimeout(350);
  expect(await scan.evaluate(el=>el.getAnimations().find(a=>a.id==='n3-scan')?.startTime)).toBe(first);
  await info.attach('I85-M-scanner',{body:await root.locator('.n3-status-icon').screenshot(),contentType:'image/png'});
  await page.emulateMedia({reducedMotion:'reduce'});
  await expect.poll(()=>scan.evaluate(el=>el.getAnimations().length)).toBe(0);
  await expect(title).toHaveText('Em execução');
  await page.emulateMedia({reducedMotion:'no-preference'});
  await expect.poll(()=>scan.evaluate(el=>el.getAnimations().some(a=>a.id==='n3-scan'))).toBe(true);
  await expect(state).toHaveAttribute('data-run-state','complete',{timeout:120000});
  await expect(scan).toHaveCount(0);
  await expect(root.locator('.churn-prediction-value')).toHaveText(['82,04%','76,66%']);
  await expect.poll(async()=> (await evidence()).filter(x=>x.selector?.includes('n3-risk-fill')).length).toBe(2);
  await expect.poll(async()=> (await evidence()).some(x=>x.selector?.includes('n3-status-title')&&x.text==='Cancelamento previsto')).toBe(true);
  // O indicador de características muda a cada candidato, porém só deve
  // animar uma vez: na conclusão da execução. As gerações podem animar
  // quando avançam, pois são atualizadas no máximo quinze vezes.
  await expect.poll(async()=> (await evidence()).filter(x=>x.selector==='n3-status-feature-values').length).toBe(1);
  const generations=(await evidence()).filter(x=>x.selector==='n3-status-generations');
  expect(generations.length).toBeGreaterThan(0);
  expect(generations.length).toBeLessThanOrEqual(15);
  for(const event of generations){
    expect(event.generation).toBe(event.chartCount);
    expect(event.options.duration).toBe(240);
  }
  const slots=(await evidence()).filter(x=>x.selector==='is-done');
  const curves=(await evidence()).filter(x=>x.selector?.includes('churn-chart-line'));
  expect(slots.length).toBeGreaterThan(0);
  expect(slots.length).toBeLessThanOrEqual(15);
  expect(curves.length).toBeGreaterThan(0);
  expect(new Set(slots.map(event=>event.slot)).size).toBe(slots.length);
  for(const event of [...slots,...curves]){
    expect(event.generation).toBe(event.chartCount);
    expect(event.options.duration).toBe(240);
  }
  for(const generation of generations){
    const batch=(await evidence()).filter(x=>x.generation===generation.generation&&
      ['n3-generation-slot','n3-generation-number','n3-generation-curve','n3-generation-point'].includes(x.id));
    expect(batch.filter(x=>x.id==='n3-generation-number')).toHaveLength(1);
    expect(batch.filter(x=>x.id==='n3-generation-slot').length).toBeGreaterThan(0);
    expect(batch.filter(x=>x.id===(generation.generation===1?'n3-generation-point':'n3-generation-curve'))).toHaveLength(2);
    expect(typeof generation.startTime).toBe('number');
    expect(batch.every(x=>x.startTime===generation.startTime)).toBe(true);
  }
  expect(generations.at(-1).generation).toBe(15);
  expect((await evidence()).filter(x=>x.selector==='n3-status-feature-values').map(x=>x.state)).toEqual(['complete']);
  // Rerun sem alteração semântica: escrever o mesmo conteúdo e observar
  // o MutationObserver sem criar transições adicionais.
  const before=(await evidence()).length;
  await title.evaluate(el=>{el.textContent=el.textContent;});
  await page.waitForTimeout(250);
  expect((await evidence()).length).toBe(before);
  await replaceMonths(page,4);
  await expect(state).toHaveAttribute('data-run-state','stale');
  await expect.poll(async()=> (await evidence()).some(x=>x.selector?.includes('n3-status-title')&&x.text==='Dados alterados')).toBe(true);
  await page.emulateMedia({reducedMotion:'reduce'});
  await expect.poll(()=>root.evaluate(el=>el.getAnimations({subtree:true}).filter(a=>a.id.startsWith('n3-')).length)).toBe(0);
  const reducedBefore=(await evidence()).length;
  await replaceMonths(page,3);
  await expect(state).toHaveAttribute('data-run-state','complete');
  await expect(root.locator('.churn-prediction-value')).toHaveText(['82,04%','76,66%']);
  await page.waitForTimeout(250);
  expect((await evidence()).length).toBe(reducedBefore);
  await info.attach('I85-M-eventos',{body:JSON.stringify(await evidence(),null,2),contentType:'application/json'});
  await ensureNoException(page);
});
