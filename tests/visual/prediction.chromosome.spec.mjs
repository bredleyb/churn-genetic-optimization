import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I75 cromossomo conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const card=page.locator('.churn-chromosome');
    await card.scrollIntoViewIfNeeded();
    const r=await measure(card);
    const rows=card.locator('.churn-gene-row');
    const first=await measure(rows.first().locator('.churn-bit').first());
    const last=await measure(rows.first().locator('.churn-bit').last());
    const second=await measure(rows.last().locator('.churn-bit').first());
    const end=await measure(rows.last().locator('.churn-bit').last());
    const legend=await measure(card.locator('.churn-chromosome-note'));
    const narrow=size.width<390;
    near(r.height,210,'altura do cartão',1);
    near(r.width,({1366:310,1024:590,768:348,390:334,320:280})[size.width],'largura do cartão',2);
    near(first.width,narrow?22:25,'largura gene',1);
    near(first.height,29,'altura gene',1);
    near(first.top-r.top,70,'primeira linha',1);
    near(second.top-r.top,108,'segunda linha',1);
    near(last.right-first.left,narrow?238:270,'largura primeira linha',1);
    near(end.right-second.left,narrow?214:242.7778,'largura segunda linha',1);
    near((first.left+last.right)/2,r.cx,'centralização primeira linha',1);
    near((second.left+end.right)/2,r.cx,'centralização segunda linha',1);
    near(legend.top-r.top,170,'legenda',1);
    await expect(card.locator('h3')).toHaveText('Subconjunto indisponível');
    await expect(rows.first().locator('.churn-bit')).toHaveCount(10);
    await expect(rows.last().locator('.churn-bit')).toHaveCount(9);
    await expect(card.locator('.churn-bit.is-unavailable')).toHaveCount(19);
    await expect(card.locator('.churn-bit[tabindex]')).toHaveCount(0);
    await expect(card.locator('.churn-bit')).toHaveText(Array(19).fill('—'));
    await expect(card.locator('.churn-bit').first()).toHaveCSS('font-size','12px');
    await expect(card.locator('.churn-gene-sample')).toHaveText(['1','0']);
    await expect(card).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(card).toHaveCSS('border-color','rgb(40, 42, 45)');
    await info.attach('I75-cromossomo-'+size.width,{body:await card.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I75-contexto-'+size.width);
    await ensureNoException(page);
  });
}
