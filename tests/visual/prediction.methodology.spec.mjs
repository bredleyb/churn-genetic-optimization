import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I710 metodologia conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const tabs=page.locator('.st-key-dashboard-prediction-tabs');
    await tabs.getByRole('tab',{name:'Metodologia',exact:true}).click();
    const root=page.locator('.n3-methodology'),stats=root.locator('.n3-method-stats'),columns=root.locator('.n3-method-columns');
    const pipeline=root.locator('.n3-method-pipeline'),limits=root.locator('.n3-method-limitations');
    const formula=root.locator('.n3-method-formula'),source=root.locator('.n3-method-source');
    await stats.scrollIntoViewIfNeeded();
    const r=await measure(root),s=await measure(stats),c=await measure(columns),
      p=await measure(pipeline),l=await measure(limits),f=await measure(formula),link=await measure(source);
    const tiles=await Promise.all((await stats.locator(':scope > div').all()).map(measure));
    const topics=await Promise.all((await root.locator('.n3-method-card').all()).map(measure));
    await info.attach('I710-geometria-'+size.width,{body:JSON.stringify({root:r,stats:s,columns:c,pipeline:p,limitations:l,formula:f,source:link,tiles,topics},null,2),contentType:'application/json'});
    const side=size.width>=1366 || size.width===768;
    near(r.width,({1366:932,1024:590,768:712,390:334,320:280})[size.width],'largura',2);
    near(s.height,side?96:204,'altura indicadores',1);
    near(c.top-s.bottom,24,'intervalo indicadores',1);
    near(link.top-c.bottom,24,'intervalo fonte',1);
    expect(tiles).toHaveLength(4);
    for(const tile of tiles){
      near(tile.height,96,'altura indicador',1);
      near(tile.width,({1366:221,1024:289,768:169,390:161,320:134})[size.width],'largura indicador',1);
    }
    if(side){
      near(l.top,p.top,'colunas alinhadas',1);
      near(l.left-p.right,49,'intervalo com divisor',1);
      near(p.width,l.width,'colunas iguais',1);
      await expect(root.locator('.n3-method-divider')).toBeVisible();
    }else{
      near(l.left,p.left,'colunas empilhadas',1);
      near(l.top-p.bottom,24,'intervalo vertical',1);
      await expect(root.locator('.n3-method-divider')).toBeHidden();
    }
    near(f.height,54,'altura fórmula',1);
    await expect(stats.locator('strong')).toHaveText(['7.043','19','26,54%','42']);
    await expect(stats.locator('strong').first()).toHaveCSS('font-size','24px');
    await expect(pipeline.locator('.n3-method-card')).toHaveCount(3);
    await expect(limits.locator('.n3-method-card')).toHaveCount(4);
    await expect(root.locator('.n3-method-card-title').first()).toHaveCSS('font-size','16px');
    await expect(root.locator('.n3-method-card p').first()).toHaveCSS('line-height','20px');
    await expect(formula).toContainText('Fitness = F1 médio (CV) − 0,02 × k/19');
    await expect(source).toHaveAttribute('href','https://www.kaggle.com/datasets/blastchar/telco-customer-churn');
    expect(await root.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
    await screenshot(page,info,'I710-inicial-'+size.width);
    await source.scrollIntoViewIfNeeded();
    await expect(source).toBeInViewport({ratio:1});
    await screenshot(page,info,'I710-fonte-'+size.width);
    await ensureNoException(page);
  });
}
