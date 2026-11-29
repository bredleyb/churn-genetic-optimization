import {test,expect} from '@playwright/test';
import {openClient,client,fields,action,tabs,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

async function centeredIcon(button){
  const geometry=await button.evaluate(el=>{
    const p=getComputedStyle(el,'::before'),r=el.getBoundingClientRect();
    const matrix=new DOMMatrixReadOnly(p.transform);
    return {width:parseFloat(p.width),height:parseFloat(p.height),position:p.position,
      x:parseFloat(p.left)+matrix.e+parseFloat(p.width)/2+el.clientLeft,
      y:parseFloat(p.top)+matrix.f+parseFloat(p.height)/2+el.clientTop,w:r.width,h:r.height};
  });
  expect(geometry.position).toBe('absolute');
  near(geometry.width,20,'ícone largura',1);near(geometry.height,20,'ícone altura',1);
  near(geometry.x,geometry.w/2,'centro horizontal ícone',1);
  near(geometry.y,geometry.h/2,'centro vertical ícone',1);
}

for(const size of [{width:1920,height:930},{width:1536,height:740},{width:1536,height:720},{width:1366,height:720}]){
  test('I78-R notebook sem recorte '+size.width+'x'+size.height,async({page},info)=>{
    await openClient(page,size);
    const workspace=page.locator('.st-key-dashboard-workspace');
    const panel=workspace.getByRole('tabpanel',{name:'Painel',exact:true});
    const scroller=fields(page);
    const cards=panel.locator('.churn-chromosome,.n3-impact,.st-key-dashboard-monitor-section');
    const p=await measure(panel);
    const cardBounds=await Promise.all((await cards.all()).map(measure));
    const clientScroll=await scroller.evaluate(el=>({distance:el.scrollHeight-el.clientHeight,top:el.scrollTop}));
    const panelScroll=await panel.evaluate(el=>({distance:el.scrollHeight-el.clientHeight,top:el.scrollTop}));
    const viewport=await page.evaluate(()=>({width:innerWidth,height:innerHeight,dpr:devicePixelRatio}));
    await info.attach('I78-R-geometria-'+size.width+'x'+size.height,{body:JSON.stringify({viewport,clientScroll,panelScroll,panel:p,cards:cardBounds},null,2),contentType:'application/json'});
    await screenshot(page,info,'I78-R-painel-'+size.width+'x'+size.height);
    expect(cardBounds.length).toBe(3);
    for(const c of cardBounds){
      expect(c.bottom,'cartão inteiro na área da aba').toBeLessThanOrEqual(p.bottom+1);
      expect(c.bottom,'cartão inteiro na viewport').toBeLessThanOrEqual(size.height-12+1);
      expect(c.left).toBeGreaterThanOrEqual(p.left-1);
      expect(c.right).toBeLessThanOrEqual(p.right+1);
    }
    expect(panelScroll.distance,'rolagem residual do Painel').toBeLessThanOrEqual(1);
    expect(clientScroll.distance,'rolagem residual no Cliente / Perfil').toBeLessThanOrEqual(1);
    const c=await measure(client(page)),a=await measure(action(page));
    near(a.height,48,'CTA sem redução',1);
    expect(a.bottom).toBeLessThanOrEqual(c.bottom);
    await expect(page.locator('[data-testid="stSelectbox"] [role="group"]:visible').first()).toHaveCSS('height','42px');
    await centeredIcon(panel.getByRole('button',{name:'Baixar log'}));
    await workspace.getByRole('tab',{name:'Terminal',exact:true}).click();
    await centeredIcon(workspace.getByRole('tabpanel',{name:'Terminal'}).getByRole('button',{name:'Baixar log'}));
    await screenshot(page,info,'I78-R-terminal-'+size.width+'x'+size.height);
    await ensureNoException(page);
  });
}

for(const size of [{width:1366,height:650},{width:1280,height:720}]){
  test('I78-R rolagem necessária acessível '+size.width+'x'+size.height,async({page},info)=>{
    await openClient(page,size);
    const panel=page.locator('.st-key-dashboard-workspace').getByRole('tabpanel',{name:'Painel'});
    const monitor=panel.locator('.st-key-dashboard-monitor-section');
    await monitor.scrollIntoViewIfNeeded();
    const m=await measure(monitor),p=await measure(panel);
    expect(m.bottom).toBeLessThanOrEqual(p.bottom+1);
    expect(m.bottom).toBeLessThanOrEqual(size.height-12+1);
    await expect(action(page)).toBeVisible();
    await tabs(page).getByRole('tab',{name:'Serviços',exact:true}).click();
    const scroller=fields(page);
    await scroller.evaluate(el=>el.scrollTop=el.scrollHeight);
    expect(await scroller.evaluate(el=>el.scrollHeight-el.clientHeight-el.scrollTop)).toBeLessThanOrEqual(2);
    await expect(action(page)).toBeInViewport({ratio:.95});
    await screenshot(page,info,'I78-R-rolagem-'+size.width+'x'+size.height);
    await ensureNoException(page);
  });
}
