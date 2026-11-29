import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:900},{width:390,height:844},{width:320,height:720}]){
  test('I72 status conforme geometria Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const status=page.locator('.n3-status');
    await status.scrollIntoViewIfNeeded();
    const r=await measure(status);
    const icon=await measure(status.locator('.n3-status-icon'));
    const bar=await measure(status.getByRole('progressbar'));
    const subset=await measure(status.locator('.n3-subset-count'));
    const height=size.width>=1366?90:size.width>=700?150:205;
    near(r.height,height,'altura Figma',1);
    near(icon.width,42,'largura ícone',1);
    near(icon.height,42,'altura ícone',1);
    near(icon.left-r.left,size.width>=1366?20:21,'inset ícone',2);
    near(icon.top-r.top,size.width>=1366?24:size.width>=700?23:15,'posição vertical do ícone',2);
    near(bar.top-r.top,size.width>=1366?59:size.width>=700?60:122,'posição dos segmentos',2);
    near(bar.height,10,'altura segmentos',1);
    near(subset.top-r.top,size.width>=1366?16:size.width>=700?93:147,'posição dos subconjuntos',size.width>=1366?1:4);
    if(size.width>=1366){
      const features=await measure(status.locator('.n3-status-feature-values'));
      const subsetLabel=await measure(status.locator('.n3-status-stat').first().locator('.n3-status-note'));
      const featureLabel=await measure(status.locator('.n3-status-stat').last().locator('.n3-status-note'));
      near(features.top-r.top,16,'Figma: posição das características',1);
      near(subsetLabel.top-r.top,48,'Figma: rótulo dos subconjuntos',1);
      near(featureLabel.top-r.top,48,'Figma: rótulo das características',1);
    }
    await expect(status).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(status).toHaveCSS('border-color','rgb(40, 42, 45)');
    await expect(status.locator('.n3-status-title')).toHaveText('Aguardando');
    await expect(status.locator('.n3-status-title')).toHaveCSS('font-size','16px');
    await expect(status.locator('.n3-status-title')).toHaveCSS('color','rgb(183, 183, 183)');
    await expect(status.locator('.n3-status-time')).toHaveText('— s decorridos');
    await expect(status.locator('.n3-status-time')).toHaveCSS('font-size','14px');
    await expect(status.locator('.n3-status-generations')).toHaveCSS('font-size','28px');
    await expect(status.locator('.n3-status-total')).toHaveCSS('font-size','18px');
    await expect(status.locator('.n3-status-segments')).toHaveCSS('column-gap','2px');
    await expect(status.locator('.n3-status-segments span')).toHaveCount(15);
    await expect(status.locator('.n3-status-segments span').first()).toHaveCSS('background-color','rgb(56, 58, 62)');
    await expect(status.getByRole('progressbar')).toHaveAttribute('aria-valuenow','0');
    expect(await status.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
    await info.attach('I72-status-'+size.width,{body:await status.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I72-contexto-'+size.width);
    await ensureNoException(page);
  });
}
