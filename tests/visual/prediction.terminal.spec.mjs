import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I78 terminal conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const tabs=page.locator('.st-key-dashboard-prediction-tabs');
    await tabs.getByRole('tab',{name:'Terminal',exact:true}).click();
    const section=page.locator('.st-key-dashboard-terminal-section');
    const card=section.locator('.st-key-dashboard-terminal-card');
    const title=card.locator('.n3-terminal-title'),header=card.locator('.st-key-dashboard-terminal-header'),
      download=card.getByRole('button',{name:'Baixar log'}),log=card.locator('.n3-terminal-log'),
      footer=section.locator('.n3-terminal-footer');
    await card.scrollIntoViewIfNeeded();
    const r=await measure(card),t=await measure(title),h=await measure(header),b=await measure(download),
      l=await measure(log),f=await measure(footer);
    await info.attach('I78-geometria-'+size.width,{body:JSON.stringify({card:r,title:t,header:h,download:b,log:l,footer:f},null,2),contentType:'application/json'});
    near(r.width,({1366:932,1024:590,768:712,390:334,320:280})[size.width],'largura',2);
    near(r.height,({1366:613,1024:593,768:540,390:420,320:420})[size.width],'altura',1);
    near(h.height,48,'cabeçalho',1);
    near(t.left-r.left,20,'inset título',1);
    near(t.top-r.top,14,'topo título',1);
    near(b.width,32,'largura download',1);
    near(b.height,32,'altura download',1);
    near(b.top-r.top,8,'topo download',1);
    near(r.right-b.right,size.width===320?4:20,'inset download',1);
    near(l.top-r.top,49,'topo fluxo',1);
    near(l.height,r.height-50,'altura fluxo',1);
    near(f.top-r.bottom,12,'intervalo rodapé',2);
    await expect(card).toHaveCSS('background-color','rgb(10, 11, 13)');
    await expect(card).toHaveCSS('border-color','rgb(56, 58, 62)');
    await expect(log).toHaveCSS('font-size','13px');
    await expect(log).toHaveCSS('line-height','19px');
    await expect(log).toBeEmpty();
    await expect(card.locator('.n3-terminal-empty')).toHaveText('Aguardando início da execução.');
    await expect(card.locator('.n3-terminal-readonly')).toHaveText('Somente leitura');
    await expect(footer).toContainText('Inicie a previsão');
    await expect(footer.locator('.n3-terminal-format')).toHaveText('.log (UTF-8)');
    await expect(download).toBeDisabled();
    await info.attach('I78-terminal-'+size.width,{body:await card.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I78-contexto-'+size.width);
    await ensureNoException(page);
  });
}
