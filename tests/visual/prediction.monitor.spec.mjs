import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I77 monitor conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const card=page.locator('.st-key-dashboard-monitor-section');
    await card.scrollIntoViewIfNeeded();
    const title=card.locator('.churn-monitor-title');
    const download=card.getByRole('button',{name:'Baixar log'});
    const console=card.locator('.churn-console-lines');
    const r=await measure(card),t=await measure(title),b=await measure(download),c=await measure(console);
    const header=await measure(card.locator('.st-key-dashboard-monitor-header'));
    await info.attach('I77-geometria-'+size.width,{body:JSON.stringify({card:r,header,title:t,download:b,console:c},null,2),contentType:'application/json'});
    near(r.height,210,'altura monitor',1);
    near(header.top-r.top,11,'topo cabeçalho',1);
    near(header.height,32,'altura cabeçalho',1);
    near(r.width,({1366:280,1024:590,768:712,390:334,320:280})[size.width],'largura monitor',2);
    near(t.left-r.left,20,'título',1);
    near(t.top-r.top,17,'topo título',1);
    near(b.width,32,'largura download',1);
    near(b.height,32,'altura download',1);
    near(b.top-r.top,11,'topo download',1);
    near(r.right-b.right,20,'inset download',1);
    near(c.left-r.left,20,'inset console',1);
    near(c.top-r.top,58,'topo console',1);
    near(c.width,r.width-40,'largura console',1);
    near(c.height,132,'altura console',1);
    await expect(card).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(card).toHaveCSS('border-color','rgb(40, 42, 45)');
    await expect(console).toHaveCSS('background-color','rgb(23, 24, 27)');
    await expect(console).toHaveCSS('border-color','rgb(56, 58, 62)');
    await expect(console).toHaveCSS('border-bottom-width','1px');
    await expect(console).toHaveCSS('font-size','11px');
    await expect(console).toHaveCSS('line-height','14px');
    await expect(console).toHaveAttribute('data-n3-log-count','0');
    await expect(console.locator('.churn-log-line')).toHaveCount(0);
    await expect(console.locator('.n3-monitor-notice')).toHaveText('Aguardando início da execução.');
    await expect(download).toBeDisabled();
    await info.attach('I77-monitor-'+size.width,{body:await card.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I77-contexto-'+size.width);
    await ensureNoException(page);
  });
}
