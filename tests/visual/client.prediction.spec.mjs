import {test,expect} from '@playwright/test';
import {predictionButtonState} from '../../src/client_scroll_cues.mjs';
import {openClient,client,action,replaceMonths,screenshot,ensureNoException} from './client.helpers.mjs';

test('CL-B01 função de estado do botão preserva as três legendas',()=>{
  expect(predictionButtonState('Calcular previsão',false)).toBe('idle');
  expect(predictionButtonState('Calcular previsão',true)).toBe('unavailable');
  expect(predictionButtonState('Calculando',true)).toBe('running');
  expect(predictionButtonState('Recalcular previsão',false)).toBe('complete');
  expect(predictionButtonState('Recalcular previsão',true)).toBe('unavailable');
  expect(predictionButtonState('Tentar novamente',false)).toBe('retry');
  expect(predictionButtonState('Tentar novamente',true)).toBe('unavailable');
});

test('CL-B02 estados cromáticos, reticências, retorno ao branco e movimento reduzido',
  async({page},info)=>{
    await openClient(page,{width:1024,height:768});
    const button=action(page);
    await expect(button).toHaveCSS('font-size','14px');
    const text=button.locator('p');
    await expect(text).toHaveCSS('font-size','14px');
    // Estados transitórios são reproduzidos na camada DOM; evita treinar o
    // algoritmo duas vezes apenas para testar cor e transição CSS.
    await button.evaluate(el=>{el.disabled=false;});
    await expect(button).toHaveCSS('background-color','rgb(245, 245, 245)');
    await button.hover();
    await expect(button).toHaveCSS('background-color','rgb(216, 216, 216)');
    await button.evaluate(el=>{el.querySelector('p').textContent='Calculando';el.disabled=true;});
    await expect(button).toHaveAttribute('data-n3-prediction-state','running');
    await expect(button).toHaveCSS('background-color','rgb(85, 88, 93)');
    await expect(button).toHaveCSS('color','rgb(245, 245, 245)');
    await expect(button).toBeDisabled();
    await expect(client(page)).toHaveAttribute('data-n3-interaction-locked','true');
    await expect(client(page)).toHaveJSProperty('inert',true);
    await expect(client(page)).toHaveAttribute('aria-busy','true');
    await expect.poll(()=>client(page).evaluate(el=>
      getComputedStyle(el,'::after').backgroundColor)).toBe('rgba(0, 0, 0, 0.48)');
    await expect.poll(async()=>text.evaluate(el=>
      getComputedStyle(el,'::after').animationName)).toBe('n3-calculating-ellipsis');
    const original=await text.evaluate(el=>getComputedStyle(el,'::after').content);
    await expect.poll(async()=>text.evaluate(el=>
      getComputedStyle(el,'::after').content),{timeout:2500,intervals:[180,180,180,180]})
      .not.toBe(original);
    await screenshot(page,info,'CL-B02-executando');
    await page.emulateMedia({reducedMotion:'reduce'});
    await expect.poll(async()=>text.evaluate(el=>
      getComputedStyle(el,'::after').animationName)).toBe('none');
    await expect.poll(async()=>text.evaluate(el=>
      getComputedStyle(el,'::after').content)).toBe('"..."');
    await page.emulateMedia({reducedMotion:'no-preference'});

    await button.evaluate(el=>{
      el.querySelector('p').textContent='Recalcular previsão';el.disabled=false;
    });
    await expect(button).toHaveAttribute('data-n3-prediction-state','complete');
    await expect(button).toHaveAttribute('data-n3-hover-ready','false');
    await expect(button).toHaveCSS('background-color','rgb(245, 245, 245)');
    await expect(button).toBeEnabled();
    await expect(client(page)).not.toHaveAttribute('data-n3-interaction-locked','true');
    await expect(client(page)).toHaveJSProperty('inert',false);
    await screenshot(page,info,'CL-B02-recalcular');
    await page.mouse.move(0,0);
    await button.hover();
    await expect(button).toHaveCSS('background-color','rgb(216, 216, 216)');
    await page.mouse.move(0,0);
    await expect(button).toHaveCSS('background-color','rgb(245, 245, 245)');
    // A supressão deve valer apenas enquanto o ponteiro não tiver saído.
    // Se estiver fora durante a conclusão, o próximo hover funciona normalmente.
    await button.evaluate(el=>{
      el.querySelector('p').textContent='Calculando';el.disabled=true;
    });
    await expect(button).toHaveAttribute('data-n3-prediction-state','running');
    await page.mouse.move(0,0);
    await button.evaluate(el=>{
      el.querySelector('p').textContent='Recalcular previsão';el.disabled=false;
    });
    await expect(button).toHaveAttribute('data-n3-prediction-state','complete');
    await expect(button).toHaveAttribute('data-n3-hover-ready','true');
    await button.hover();
    await expect(button).toHaveCSS('background-color','rgb(216, 216, 216)');
  });

test('CL-B03 integração real: cálculo, conclusão, legenda e dados alterados',
  async({page},info)=>{
    test.slow();
    await openClient(page,{width:1024,height:768});
    const button=action(page);
    if(await button.isDisabled()){
      test.skip(true,'Requer CSV original em data/raw para executar a otimização genética.');
    }
    await expect(button).toHaveText('Calcular previsão');
    await button.click();
    await expect(button).toBeDisabled();
    await expect(page.locator('.churn-workspace-heading[data-run-state="running"]'))
      .toBeVisible({timeout:30000});
    await expect(button).toContainText('Calculando');
    await expect(page.locator('.churn-workspace-heading')).toHaveText('Previsão');
    await expect(page.locator('.churn-workspace-heading .churn-run-icon')).toHaveCount(0);
    await expect(client(page)).toHaveAttribute('data-n3-interaction-locked','true');
    await expect(client(page)).toHaveJSProperty('inert',true);
    // Mesmo com clique e digitação durante o treino, o formulário não muda
    // e nenhuma atualização interrompe a execução genética em andamento.
    const charge = page.locator('input[aria-label="Cobrança mensal"]');
    const originalCharge = await charge.inputValue();
    const bounds = await charge.boundingBox();
    expect(bounds).toBeTruthy();
    await page.mouse.click(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
    await page.keyboard.press('ControlOrMeta+A');
    await page.keyboard.type('175');
    await expect(charge).toHaveValue(originalCharge);
    await expect(charge).not.toBeFocused();
    // Ctrl+A fora do input seleciona a página. Limpar apenas a seleção
    // da evidência, após verificar a proteção da entrada.
    await page.evaluate(()=>window.getSelection()?.removeAllRanges());
    await screenshot(page,info,'CL-B03-processando');
    await expect(page.locator('.churn-workspace-heading[data-run-state="complete"]'))
      .toBeVisible({timeout:600000});
    await expect(button).toBeEnabled();
    await expect(button).toContainText('Recalcular previsão');
    await expect(client(page)).toHaveJSProperty('inert',false);
    await expect(client(page)).not.toHaveAttribute('data-n3-interaction-locked','true');
    await expect(button).toHaveCSS('background-color','rgb(245, 245, 245)');
    await expect(page.locator('.churn-comparison .churn-model')).toHaveCount(2);
    await expect(page.locator('.n3-status .n3-status-title')).toHaveText('Cancelamento previsto');
    await expect(page.locator('.n3-status .n3-subset-count')).toHaveText('121');
    await expect(page.locator('.n3-status .n3-feature-count')).toHaveText('9');
    await expect(page.locator('.n3-status .n3-status-reduction')).toHaveText('−52,6%');
    await expect(page.locator('.n3-status-identity')).toHaveCSS('color','rgb(255, 100, 100)');
    await expect(page.locator('.n3-status-generations')).toHaveText('15');
    await expect(page.locator('.n3-status-segments .is-done')).toHaveCount(15);
    await screenshot(page,info,'I72-cancelamento-1024');
    await expect(page.locator('.n3-status [role="progressbar"]')).toHaveAttribute('aria-valuenow','15');
    await expect(page.locator('.n3-risk-fill')).toHaveCount(2);
    for(const value of await page.locator('.churn-prediction-value').all()){
      await expect(value).toHaveCSS('color','rgb(255, 100, 100)');
      await expect(value).toHaveCSS('font-size','36px');
      await expect(value.locator('.n3-prob-suffix')).toHaveCSS('font-size','24px');
    }
    for(const fill of await page.locator('.n3-risk-fill').all())await expect(fill).toHaveCSS('height','7px');
    await expect(page.locator('.churn-outcome')).toHaveText(['Probabilidade de cancelamento','Probabilidade de cancelamento']);
    await expect(page.locator('.n3-risk-threshold')).toHaveCount(2);
    await expect(page.locator('.n3-f1-line')).toHaveCount(1);
    await expect(page.locator('.n3-fitness-line')).toHaveCount(1);
    await expect(page.locator('.n3-chart-point')).toHaveCount(15);
    const chart=page.locator('.churn-chart');
    await expect(chart.locator('.churn-chart-axis-y span')).toHaveText(['0,62','0,59','0,56']);
    await expect(chart.locator('.churn-chart-grid line')).toHaveCount(7);
    const coordinates=await chart.evaluate(el=>{
      const series=selector=>el.querySelector(selector).getAttribute('points').split(' ').map(p=>p.split(',').map(Number));
      return {f1:series('.n3-f1-line'),fitness:series('.n3-fitness-line'),
        markers:[...el.querySelectorAll('.n3-chart-point')].map(g=>[...g.querySelectorAll('circle')].map(c=>[Number(c.getAttribute('cx')),Number(c.getAttribute('cy'))]))};
    });
    expect(coordinates.f1).toHaveLength(15);
    expect(coordinates.fitness).toHaveLength(15);
    expect(coordinates.markers).toEqual(coordinates.fitness.map((p,i)=>[p,coordinates.f1[i]]));
    for(const [i,[x,y]] of coordinates.f1.entries()){
      expect(x).toBeCloseTo(5+987*i/14,2);
      expect(y).toBeGreaterThanOrEqual(0);
      expect(y).toBeLessThanOrEqual(240);
      expect(coordinates.fitness[i][1]).toBeGreaterThanOrEqual(y);
      expect(coordinates.fitness[i][1]).toBeLessThanOrEqual(240);
    }
    await expect(page.locator('.churn-chromosome h3')).toHaveText('Cromossomo selecionado');
    await expect(page.locator('.churn-chart h3')).toHaveText('Desempenho por geração');
    await expect(page.locator('.n3-impact h3')).toHaveText('Diferenças entre modelos');
    await expect(page.locator('.n3-history-note')).toHaveCount(0);
    await expect(page.locator('.churn-bit')).toHaveCount(19);
    await expect(page.locator('.churn-bit.is-on')).toHaveCount(9);
    await expect(page.locator('.churn-bit.is-off')).toHaveCount(10);
    await expect(page.locator('.churn-bit')).toHaveText(['0','1','0','0','1','0','1','1','0','1','0','0','0','0','1','1','1','0','1']);
    await expect(page.locator('.churn-bit.is-on').first()).toHaveCSS('background-color','rgb(245, 245, 245)');
    await expect(page.locator('.churn-bit.is-off').first()).toHaveCSS('background-color','rgb(23, 24, 27)');
    const firstGene=page.locator('.churn-bit').first();
    await firstGene.scrollIntoViewIfNeeded();
    await firstGene.focus();
    await expect(page.getByRole('tooltip')).toContainText('Gene 1');
    await expect(page.getByRole('tooltip')).toContainText('Valor do cliente');
    await page.keyboard.press('Escape');
    await expect(page.getByRole('tooltip')).toBeHidden();
    const firstPoint=page.locator('.n3-chart-point').first();
    await firstPoint.scrollIntoViewIfNeeded();
    await firstPoint.focus();
    await expect(page.getByRole('tooltip')).toContainText('Geração 1');
    await expect(page.getByRole('tooltip')).toContainText('Fitness');
    await page.keyboard.press('Escape');
    // Cada região analítica deve expor seu conteúdo real por foco e fechar
    // sem deixar outro tooltip ou descrição ativa.
    const tip=page.getByRole('tooltip');
    for(const [selector,total,prefix] of [['.churn-bit[data-n3-tip]',19,'Gene'],['.n3-chart-point',15,'Geração']]){
      const targets=page.locator(selector);
      await expect(targets).toHaveCount(total);
      for(let i=0;i<total;i++){
        const target=targets.nth(i);
        await target.scrollIntoViewIfNeeded();
        await target.focus();
        if(!await tip.isVisible()) await page.keyboard.press('Enter');
        await expect(tip.locator('strong')).toContainText(prefix+' '+(i+1));
        const fields=JSON.parse(await target.getAttribute('data-n3-tip-fields'));
        await expect(tip.locator('.n3-tip-label')).toHaveText(fields.map(p=>p[0]));
        await expect(tip.locator('.n3-tip-value')).toHaveText(fields.map(p=>p[1]));
        await expect(tip).toHaveCSS('width','220px');
        await expect(tip.locator('strong')).toHaveCSS('font-size','13px');
        await expect(tip.locator('strong')).toHaveCSS('font-weight','600');
        for(const label of await tip.locator('.n3-tip-label').all()){
          await expect(label).toHaveCSS('font-size','12px');
          await expect(label).toHaveCSS('line-height','16px');
          await expect(label).toHaveCSS('font-weight','400');
          await expect(label).toHaveCSS('color','rgb(183, 183, 183)');
        }
        for(const value of await tip.locator('.n3-tip-value').all()){
          await expect(value).toHaveCSS('font-size','13px');
          await expect(value).toHaveCSS('line-height','18px');
          await expect(value).toHaveCSS('font-weight','500');
          await expect(value).toHaveCSS('color','rgb(245, 245, 245)');
        }
        const box=await tip.boundingBox(), viewport=page.viewportSize();
        expect(box.x).toBeGreaterThanOrEqual(7);
        expect(box.y).toBeGreaterThanOrEqual(7);
        expect(box.x+box.width).toBeLessThanOrEqual(viewport.width-7);
        expect(box.y+box.height).toBeLessThanOrEqual(viewport.height-7);
        expect(await tip.evaluate(el=>el.scrollHeight-el.clientHeight)).toBeLessThanOrEqual(1);
        const geometry=await tip.evaluate(el=>{
          const r=n=>n.getBoundingClientRect();
          const box=r(el), rows=[r(el.querySelector('strong')),...[...el.querySelectorAll('.n3-tooltip-body p')].map(r)];
          return {left:rows.map(p=>p.left-box.left),top:rows[0].top-box.top,
            gaps:rows.slice(1).map((p,i)=>p.top-rows[i].bottom),bottom:box.bottom-rows.at(-1).bottom};
        });
        expect(geometry.left).toEqual(Array(5).fill(12));
        expect(geometry.top).toBe(8);
        expect(geometry.gaps).toEqual([2,2,2,2]);
        expect(geometry.bottom).toBe(8);
        if(prefix==='Geração'||i===4)expect(box.height).toBe(110);
        if(prefix==='Gene'){
          expect(fields[0][0]).toBe('Valor do cliente');
          expect(fields[1]).toEqual(['Participação no modelo',(await target.textContent())==='1'?'Incluída (1)':'Excluída (0)']);
          if(i===4)expect(fields[0][1]).toBe('3 meses');
          if(i===17)expect(fields[0][1]).toBe('95,50');
          if(i===18)expect(fields[0][1]).toBe('286,50');
        }else{
          expect(fields.map(p=>p[0])).toEqual(['F1-score (CV)','Fitness']);
          for(const [,v] of fields)expect(v).toMatch(/^-?\d+,\d{4,6}$/);
          expect(240*(.62-Number(fields[0][1].replace(',','.')))/.06).toBeCloseTo(coordinates.f1[i][1],1);
          expect(240*(.62-Number(fields[1][1].replace(',','.')))/.06).toBeCloseTo(coordinates.fitness[i][1],1);
        }
        if((prefix==='Gene'&&[4,16,17,18].includes(i))||(prefix==='Geração'&&[0,14].includes(i))){
          await info.attach('I85-'+prefix+'-'+(i+1),{body:await tip.screenshot({animations:'disabled'}),contentType:'image/png'});
        }
        await expect(page.locator('[data-n3-tip-open="true"]')).toHaveCount(1);
        await page.keyboard.press('Escape');
        await expect(tip).toBeHidden();
      }
    }
    await expect(page.locator('.n3-impact .churn-metric dd')).toHaveText(['−0,0172','−2,14','+8']);
    for(const metric of await page.locator('.n3-impact .churn-metric dd').all())await expect(metric).toHaveCSS('color','rgb(245, 245, 245)');
    await expect(page.locator('.churn-workspace-heading')).toHaveText('Previsão');
    await expect(page.locator('.churn-workspace-heading .churn-run-icon')).toHaveCount(0);
    await expect(page.locator('.n3-status-icon svg')).toHaveCount(1);
    await page.evaluate(()=>window.getSelection()?.removeAllRanges());
    await screenshot(page,info,'CL-B03-concluido');

    await replaceMonths(page,4);
    await expect(page.locator('.churn-workspace-heading[data-run-state="stale"]'))
      .toBeVisible();
    await expect(page.locator('.churn-comparison .churn-state'))
      .toHaveText('Dados alterados');
    await expect(page.locator('.n3-risk-fill')).toHaveCount(0);
    await expect(page.locator('.churn-chromosome h3')).toHaveText('Cromossomo selecionado');
    await expect(page.locator('.churn-chart h3')).toHaveText('Desempenho por geração');
    await expect(page.locator('.n3-impact h3')).toHaveText('Diferenças entre modelos');
    await expect(page.locator('.churn-chromosome .n3-history-note')).toHaveText('Execução anterior');
    await expect(page.locator('.churn-chart .n3-history-short')).toBeVisible();
    await expect(page.locator('.churn-chart .n3-history-short')).toHaveText('Histórico');
    await expect(page.locator('.n3-impact .n3-history-note')).toHaveText('Execução anterior');
    await expect(page.locator('.n3-status .n3-status-title')).toHaveText('Dados alterados');
    await expect(page.locator('.n3-status-time')).toContainText('Última execução');
    await expect(button).toContainText('Recalcular previsão');
    await expect(button).toBeEnabled();
    await ensureNoException(page);
    await screenshot(page,info,'CL-B03-dados-alterados');
    const historicGene=page.locator('.churn-bit').nth(4);
    await historicGene.scrollIntoViewIfNeeded({timeout:10000});
    await historicGene.focus({timeout:10000});
    await expect(tip.locator('.n3-tip-value').first()).toHaveText('3 meses');
    await page.keyboard.press('Escape');
    await expect(tip).toBeHidden();
    // Voltar ao snapshot recupera as previsões sem nova execução.
    await replaceMonths(page,3);
    await expect(page.locator('.churn-workspace-heading')).toHaveAttribute('data-run-state','complete');
    await expect(page.locator('.churn-prediction-value')).toHaveText(['82,04%','76,66%']);
    await expect(page.locator('.n3-status .n3-subset-count')).toHaveText('121');
    await expect(button).toBeEnabled();
    // Reutilizar o snapshot real, sem novo treinamento, para testar os dois
    // formatos analíticos em viewport desktop e nas duas variantes móveis.
    for(const size of [{width:1366,height:768},{width:390,height:844},{width:320,height:720}]){
      await page.setViewportSize(size);
      for(const [selector,index,title] of [['.churn-bit',4,'Gene 5 · Tempo como cliente'],['.n3-chart-point',14,'Geração 15']]){
        const target=page.locator(selector).nth(index);
        await target.scrollIntoViewIfNeeded({timeout:10000});
        await target.focus({timeout:10000});
        if(!await tip.isVisible())await page.keyboard.press('Enter');
        await expect(tip.locator('strong')).toHaveText(title);
        const rect=await tip.boundingBox();
        expect(rect.width).toBe(220);
        expect(rect.height).toBe(110);
        expect(rect.x).toBeGreaterThanOrEqual(7);
        expect(rect.y).toBeGreaterThanOrEqual(7);
        expect(rect.x+rect.width).toBeLessThanOrEqual(size.width-7);
        expect(rect.y+rect.height).toBeLessThanOrEqual(size.height-7);
        await info.attach('I85-'+selector.slice(1)+'-'+size.width,{body:await tip.screenshot({animations:'disabled'}),contentType:'image/png'});
        await page.keyboard.press('Escape');
        await expect(tip).toBeHidden();
      }
    }
    await ensureNoException(page);
  });
