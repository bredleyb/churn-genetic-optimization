import {test,expect} from '@playwright/test';
import {openClient, screenshot, ensureNoException} from './client.helpers.mjs';

for (const width of [1366,1024,390,320]) {
  test('PR-A01 tooltip informativo com teclado, clique e limites '+width, async({page},info)=>{
    await openClient(page,{width,height:768});
    const trigger=page.getByRole('button',{name:'Informações: Referência',exact:true});
    await trigger.scrollIntoViewIfNeeded();
    await trigger.focus();
    const tip=page.getByRole('tooltip');
    await expect(tip).toBeVisible();
    await expect(tip).toContainText('probabilidade de cancelamento');
    const box=await tip.boundingBox();
    expect(box.x).toBeGreaterThanOrEqual(7);
    expect(box.x+box.width).toBeLessThanOrEqual(width-7);
    expect(box.y).toBeGreaterThanOrEqual(7);
    expect(box.y+box.height).toBeLessThanOrEqual(761);
    await expect(trigger).toHaveAttribute('aria-describedby','n3-workspace-tooltip');
    await screenshot(page,info,'PR-A01-tooltip-'+width);
    await page.keyboard.press('Escape');
    await expect(tip).toBeHidden();
    await expect(trigger).toBeFocused();
    await trigger.click();
    await expect(tip).toBeVisible();
    await trigger.click();
    await expect(tip).toBeHidden();
    await expect(page.locator('.churn-bit[data-n3-tip]')).toHaveCount(0);
    await ensureNoException(page);
  });
}

test('PR-A02 toque abre e fecha tooltip informativo',async({browser})=>{
  const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});
  const page=await context.newPage();
  try {
    await openClient(page,{width:390,height:844});
    const trigger=page.getByRole('button',{name:'Informações: Seleção genética',exact:true});
    await trigger.tap();
    await expect(page.getByRole('tooltip')).toBeVisible();
    await trigger.tap();
    await expect(page.getByRole('tooltip')).toBeHidden();
    await ensureNoException(page);
  } finally { await context.close(); }
});


for (const width of [1366,1024,390,320]) {
  test('I711 tooltip resumo: geometria, hover e saída '+width,async({page},info)=>{
    await openClient(page,{width,height:768});
    const trigger=page.getByRole('button',{name:'Informações: Impacto da seleção',exact:true});
    await trigger.scrollIntoViewIfNeeded();
    await trigger.hover();
    const tip=page.getByRole('tooltip');
    await expect(tip).toBeVisible();
    await expect(tip).toHaveCSS('width','270px');
    await expect(tip).toContainText('Δ = genético − referência');
    await expect(tip.locator('strong')).toHaveCSS('font-size','14px');
    await expect(tip.locator('p')).toHaveCSS('line-height','16px');
    const [b,a]=await Promise.all([tip.boundingBox(),trigger.boundingBox()]);
    expect(b.x).toBeGreaterThanOrEqual(7);
    expect(b.x+b.width).toBeLessThanOrEqual(width-7);
    expect(b.y).toBeGreaterThanOrEqual(7);
    expect(b.y+b.height).toBeLessThanOrEqual(761);
    if(a.y>=b.height+14) {
      await expect(tip).toHaveAttribute('data-placement','above');
      expect(Math.abs(a.y-b.y-b.height-6)).toBeLessThanOrEqual(1);
    }
    await tip.hover();
    await page.waitForTimeout(250);
    await expect(tip).toBeVisible();
    await screenshot(page,info,'I711-impacto-'+width);
    await page.mouse.move(1,1);
    await expect(tip).toBeHidden();
    await expect(trigger).not.toHaveAttribute('aria-describedby','n3-workspace-tooltip');
    await trigger.focus();
    await expect(tip).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(tip).toBeHidden();
    await expect(trigger).toBeFocused();
    await expect(page.locator('#n3-workspace-tooltip')).toHaveCount(1);
    await ensureNoException(page);
  });
}


test('I711 tooltip fecha quando o alvo sai da área visível',async({page},info)=>{
  await openClient(page,{width:1024,height:768});
  const panel=page.locator('.st-key-dashboard-prediction-tabs').getByRole('tabpanel',{name:'Painel',exact:true});
  const trigger=panel.getByRole('button',{name:'Informações: Referência',exact:true});
  await trigger.scrollIntoViewIfNeeded();
  await trigger.click();
  const tip=page.getByRole('tooltip');
  await expect(tip).toBeVisible();
  // Rolar o elemento final pela cadeia de scrollports efetivos, em vez
  // de presumir que o tabpanel é o nó que efetivamente rola.
  const monitor=panel.locator('.st-key-dashboard-monitor-section');
  await monitor.scrollIntoViewIfNeeded();
  await expect(monitor).toBeInViewport({ratio:0.8});
  await expect(trigger).not.toBeInViewport();
  await expect(tip).toBeHidden();
  await expect(trigger).not.toHaveAttribute('aria-describedby','n3-workspace-tooltip');
  await trigger.scrollIntoViewIfNeeded();
  await trigger.click();
  await expect(tip).toBeVisible();
  await screenshot(page,info,'I711-tooltip-restaurado');
  await page.locator('.st-key-dashboard-prediction-tabs').getByRole('tab',{name:'Terminal',exact:true}).click();
  await expect(tip).toBeHidden();
  await ensureNoException(page);
});
