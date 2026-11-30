import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I76 impacto conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const card=page.locator('.n3-impact');
    await card.scrollIntoViewIfNeeded();
    const r=await measure(card),title=await measure(card.locator('h3')),
      metrics=await measure(card.locator('.churn-metrics')),
      divider=await measure(card.locator('.n3-impact-divider')),
      link=card.getByRole('link',{name:'Ver métricas completas',exact:true}),
      action=await measure(link);
    near(r.height,210,'altura do cartão',1);
    near(r.width,({1366:310,1024:590,768:348,390:334,320:280})[size.width],'largura do cartão',2);
    near(title.left-r.left,20,'inset título',1);
    near(metrics.left-r.left,20,'inset indicadores',1);
    near(metrics.width,r.width-40,'largura dos indicadores',1);
    near(metrics.top-r.top,77.5,'topo indicadores',1);
    near(metrics.height,65,'altura indicadores',1);
    for(const cell of await card.locator('.churn-metric').all()){
      const c=await measure(cell),v=await measure(cell.locator('dd')),l=await measure(cell.locator('dt'));
      near(c.width,metrics.width/3,'colunas iguais',1);
      near(v.top-r.top,77.5,'topo valor',1);
      near(l.top-r.top,112.5,'topo rótulo',1);
      await expect(cell.locator('dd')).toHaveCSS('font-size','20px');
      await expect(cell.locator('dd')).toHaveCSS('color','rgb(245, 245, 245)');
      await expect(cell.locator('dt')).toHaveCSS('font-size','12px');
    }
    near(divider.top-r.top,151,'divisor',1);
    near(action.top-r.top,161,'ação',1);
    near(action.height,29,'altura ação',1);
    near(action.width,r.width-40,'largura ação',1);
    await expect(card).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(card).toHaveCSS('border-color','rgb(40, 42, 45)');
    await expect(card.locator('h3')).toHaveText('Diferenças entre modelos');
    await expect(card.locator('.n3-history-note')).toHaveCount(0);
    await expect(card.locator('dd')).toHaveText(['—','—','—']);
    await expect(card.locator('dt')).toHaveText(['Δ F1-score','Δ Recall (p.p.)','Δ Falsos neg.']);
    await info.attach('I76-impacto-'+size.width,{body:await card.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I76-contexto-'+size.width);
    await link.click();
    await expect(page.locator('.st-key-dashboard-workspace').getByRole('tab',{name:'Métricas',exact:true})).toHaveAttribute('aria-selected','true');
    await ensureNoException(page);
  });
}
