import {test,expect} from '@playwright/test';
import {action,replaceMonths,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:320,height:720}]){
  test('I85-M-R2 abertura bloqueia até fontes prontas e não repete '+size.width,async({page},info)=>{
    await page.setViewportSize(size);
    const reduced=size.width===320;
    if(reduced)await page.emulateMedia({reducedMotion:'reduce'});
    let release;
    const gate=new Promise(resolve=>{release=resolve;});
    let requested=false;
    await page.route('**/FamiljenGrotesk-Variable.ttf',async route=>{
      requested=true;
      await gate;
      await route.continue();
    });
    try {
      await page.goto('/',{waitUntil:'domcontentloaded'});
      const overlay=page.locator('#n3-startup');
      const shell=page.locator('.st-key-dashboard-shell');
      await expect(overlay).toBeVisible({timeout:30000});
      await expect.poll(()=>requested).toBe(true);
      await expect(shell).toBeAttached();
      await expect(action(page)).toBeAttached();
      await expect(shell).toHaveCSS('visibility','hidden');
      await action(page).evaluate(el=>el.focus());
      expect(await action(page).evaluate(el=>document.activeElement===el)).toBe(false);
      expect(await page.evaluate(()=>Boolean(document.elementFromPoint(innerWidth/2,innerHeight/2)?.closest('#n3-startup')))).toBe(true);
      if(reduced)await expect(overlay.locator('.n3-startup-scan')).toHaveCSS('animation-name','none');
      await info.attach('I85-M-R2-abertura-'+size.width,{body:await page.screenshot(),contentType:'image/png'});
      release();
      await expect(page.locator('html')).toHaveAttribute('data-n3-startup','ready',{timeout:30000});
      await expect(overlay).toBeHidden();
      await expect(shell).toHaveCSS('visibility','visible');
      await expect(shell).toHaveJSProperty('inert',false);
      await expect(action(page)).toBeVisible();
      await replaceMonths(page,4);
      await expect(page.locator('html')).toHaveAttribute('data-n3-startup','ready');
      await expect(overlay).toBeHidden();
      await expect(shell).toHaveJSProperty('inert',false);
      await ensureNoException(page);
    }finally{release();}
  });
}
