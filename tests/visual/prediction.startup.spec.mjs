import {test,expect} from '@playwright/test';
import {action,replaceMonths,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:320,height:720}]){
  test('I85-M-R2 abertura bloqueia até fontes prontas e não repete '+size.width,async({page},info)=>{
    test.setTimeout(45000);
    await page.setViewportSize(size);
    const reduced=size.width===320;
    if(reduced)await page.emulateMedia({reducedMotion:'reduce'});
    let release;
    const gate=new Promise(resolve=>{release=resolve;});
    let requested=false;
    // Captura direta do Chromium: page.screenshot() aguarda document.fonts.ready,
    // o que criaria um deadlock com a fonte retida por este próprio teste.
    const captureWhileLoading=async()=>{
      const session=await page.context().newCDPSession(page);
      let timeout;
      try {
        const result=await Promise.race([
          session.send('Page.captureScreenshot',{format:'png',fromSurface:true}),
          new Promise((_,reject)=>{timeout=setTimeout(()=>reject(new Error('Captura da abertura excedeu 2500 ms')),2500);}),
        ]);
        return Buffer.from(result.data,'base64');
      } finally {
        clearTimeout(timeout);
        release();
        await session.detach();
      }
    };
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
      const blocked=await page.evaluate(()=>({
        fontStatus:document.fonts.status,
        overlayVisibility:getComputedStyle(document.getElementById('n3-startup')).visibility,
        shellVisibility:getComputedStyle(document.querySelector('.st-key-dashboard-shell')).visibility,
        startupState:document.documentElement.dataset.n3Startup??null,
      }));
      expect(blocked.fontStatus).toBe('loading');
      expect(blocked.overlayVisibility).toBe('visible');
      expect(blocked.shellVisibility).toBe('hidden');
      expect(blocked.startupState).toBeNull();
      const capture=await captureWhileLoading();
      await info.attach('I85-M-R2-abertura-'+size.width,{body:capture,contentType:'image/png'});
      await info.attach('I85-M-R2-bloqueio-'+size.width,{body:JSON.stringify(blocked,null,2),contentType:'application/json'});
      await expect(page.locator('html')).toHaveAttribute('data-n3-startup','ready',{timeout:30000});
      await expect(overlay).toBeHidden();
      await expect.poll(()=>page.evaluate(()=>Array.from(document.fonts).some(face=>
        face.family.replace(/["']/g,'')==='Familjen Grotesk' && face.status==='loaded')),{timeout:5000}).toBe(true);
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
