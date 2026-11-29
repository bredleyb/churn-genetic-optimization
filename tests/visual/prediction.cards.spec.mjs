import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

async function assertProbabilityGeometry(page,size){
  const models=page.locator('.churn-comparison .churn-model');
  const cards=await models.all();
  expect(cards.length).toBe(2);
  const [a,b]=await Promise.all(cards.map(measure));
  const desktop=size.width>=1366;
  const sideBySide=desktop || (size.width>=700 && size.width<1024);
  const expectedHeight=desktop?146:158;
  for(const card of cards){
    const bounds=await measure(card);
    const track=await measure(card.locator('.n3-risk-track'));
    const marker=await measure(card.locator('.n3-risk-threshold'));
    const value=await measure(card.locator('.churn-prediction-value'));
    const legend=await measure(card.locator('.churn-outcome'));
    near(bounds.height,expectedHeight,'altura do cartão',1);
    near(track.left-bounds.left,desktop?20:21,'margem do trilho',1);
    near(bounds.right-track.right,desktop?20:21,'margem direita',1);
    near(track.top-bounds.top,desktop?99:112,'topo do trilho',1);
    near(track.height,11,'altura do trilho',1);
    near(marker.width,2,'largura limiar',1);
    near(marker.height,19,'altura limiar',1);
    near(marker.cx,track.cx,'limiar 50%',1);
    near(value.right,track.right,'valor alinhado à direita',1);
    near(legend.left,track.left,'legenda alinhada à esquerda',1);
    await expect(card).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(card).toHaveCSS('border-color','rgb(40, 42, 45)');
    await expect(card.locator('.churn-outcome')).toHaveText('Probabilidade de cancelamento');
    await expect(card.locator('.churn-model-name')).toHaveCSS('font-size','15px');
    const fill=card.locator('.n3-risk-fill');
    if(await fill.count()){
      const f=await measure(fill);
      near(f.height,7,'altura do preenchimento',1);
      near(f.top-track.top,2,'centralização do preenchimento',1);
      const fraction=Number((await fill.getAttribute('style')).match(/width:([\d.]+)%/)[1])/100;
      near(f.width,track.width*fraction,'comprimento proporcional',1);
    }
  }
  if(sideBySide){near(b.top,a.top,'cartões na mesma linha',1);near(b.left-a.right,16,'intervalo horizontal',1);}
  else{near(b.left,a.left,'cartões empilhados',1);near(b.top-a.bottom,10,'intervalo vertical',1);}
}

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I73 geometria dos cartões '+size.width,async({page},info)=>{
    await openClient(page,size);
    await assertProbabilityGeometry(page,size);
    await expect(page.locator('.churn-prediction-value')).toHaveText(['—','—']);
    await expect(page.locator('.n3-risk-fill')).toHaveCount(0);
    const pair=page.locator('.churn-comparison');
    await pair.scrollIntoViewIfNeeded();
    await info.attach('I73-modelos-'+size.width,{body:await pair.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I73-contexto-'+size.width);
    await ensureNoException(page);
  });
}
