import {test,expect} from '@playwright/test';
import {VIEWPORTS,openClient,client,fields,footer,action,tabs,profileCircles,profileActions,fieldGroup,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of VIEWPORTS){
  test('CL-L01 geometria e capturas '+size.width+'x'+size.height,async({page},info)=>{
    await openClient(page,size);
    const panel=await measure(client(page)),scroll=await measure(fields(page));
    const foot=await measure(footer(page)),btn=await measure(action(page));
    const edge = 12;
    const workspace = await measure(page.locator('.st-key-dashboard-workspace'));
    near(panel.left,edge,'padding externo esquerdo',2);
    near(panel.top,edge,'padding superior do dashboard',2);
    if(size.width<1024){
      near(workspace.left,panel.left,'painéis empilhados',2);
      near(workspace.right,panel.right,'largura dos painéis',2);
      near(workspace.top-panel.bottom,12,'intervalo vertical',2);
      if(size.width<700) near(panel.height,Math.min(744,size.height-24),'altura móvel',2);
      else expect(panel.height).toBeGreaterThan(400);
    }else{
      near(size.width-workspace.right,edge,'padding externo direito do dashboard',2);
      near(size.height-workspace.bottom,edge,'padding inferior do dashboard',2);
      near(panel.width,366,'largura Cliente desktop',2);
      near(panel.top,workspace.top,'painéis compartilham o topo',2);
      near(panel.bottom,workspace.bottom,'painéis compartilham a base',2);
      near(workspace.left-panel.right,12,'intervalo horizontal',2);
    }
    const pageOverflow=await page.evaluate(()=>({
      x:document.documentElement.scrollWidth-window.innerWidth,
      y:document.documentElement.scrollHeight-window.innerHeight,
    }));
    expect(pageOverflow.x,'overflow horizontal da página').toBeLessThanOrEqual(2);
    expect(pageOverflow.y,'overflow vertical da página').toBeLessThanOrEqual(2);
    expect(foot.bottom).toBeLessThanOrEqual(panel.bottom+1);
    expect(btn.left).toBeGreaterThan(scroll.left+7);
    expect(btn.right).toBeLessThan(scroll.right-7);
    expect(btn.height).toBe(48);
    await expect(profileCircles(page)).toHaveCount(3);
    await expect(profileActions(page)).toHaveCount(2);
    const label=await measure(page.locator('.churn-profile-label'));
    const first=await measure(profileCircles(page).first());
    near(label.left,btn.left,'rótulo do perfil',2);
    near(first.left,btn.left,'círculos',2);
    const acts=await Promise.all((await profileActions(page).all()).map(measure));
    for(const [i,rect] of acts.entries()){
      near(rect.width,first.width,'dimensão ação '+i,1);
      near(rect.height,first.height,'altura ação '+i,1);
      near(rect.cy,first.cy,'eixo ação '+i,2);
    }
    expect(acts[0].left).toBeLessThan(acts[1].left);
    const radii=await Promise.all([profileCircles(page).first(),...await profileActions(page).all()]
      .map(el=>el.evaluate(node=>parseFloat(getComputedStyle(node).borderTopLeftRadius))));
    expect(radii[0]).toBeGreaterThan(radii[1]+3);
    near(radii[1],4,'restaurar quadrado',1);near(radii[2],4,'excluir quadrado',1);

    const tenure=await measure(page.locator('.n3-tenure-field'));
    const contract=await measure(fieldGroup(page,'Tipo de contrato'));
    const internet=await measure(fieldGroup(page,'Serviço de internet'));
    const charge=await measure(page.locator(
      '[data-testid="stNumberInput"]:has(input[aria-label="Cobrança mensal"]) [data-testid="stNumberInputContainer"]'));
    const clientContentWidth=await client(page).evaluate(el=>{
      const css=getComputedStyle(el);
      return el.clientWidth-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);
    });
    if(clientContentWidth<=335){
      near(tenure.left,contract.left,'Campo rápido empilhado posição',2);
      near(tenure.width,contract.width,'Campo rápido empilhado largura',2);
    }else{
      expect(contract.left,
        'Em largura suficiente, campos rápidos devem ocupar duas colunas')
        .toBeGreaterThan(tenure.right+2);
    }
    near(tenure.left,internet.left,'Tempo/Serviço posição',2);
    near(tenure.width,internet.width,'Tempo/Serviço largura',2);
    near(contract.left,charge.left,'Contrato/Cobrança posição',2);
    near(contract.width,charge.width,'Contrato/Cobrança largura',2);
    near(tenure.left,btn.left,'início dos campos',2);
    near(charge.right,btn.right,'fim dos campos',2);
    for(const rect of [tenure,contract,internet,charge]){
      near(rect.height,42,'altura padronizada',2);
      expect(rect.right).toBeLessThanOrEqual(scroll.right-6);
    }
    if(size.width>=700&&size.width<1024){
      expect(contract.left).toBeGreaterThan(tenure.right);
      near(tenure.top,contract.top,'campos rápidos tablet',2);
    }
    const heading=await measure(page.getByRole('heading',{name:'Cliente',exact:true}));
    near(heading.cx,panel.cx,'título centralizado',2);
    // Rótulos devem manter uma linha: se quebrarem, os campos rápidos
    // deixam de formar duas linhas horizontalmente alinhadas.
    for(const label of ['Tipo de contrato','Cobrança mensal']){
      const node=page.locator('.st-key-dashboard-quick-fields [data-testid="stWidgetLabel"] p')
        .filter({hasText:label}).first();
      const rectangle=await measure(node);
      expect(rectangle.height,label+' quebrou em múltiplas linhas')
        .toBeLessThanOrEqual(21);
    }
    const colors=await client(page).evaluate(el=>({
      surface:getComputedStyle(el).backgroundColor,
      border:getComputedStyle(el).borderColor,
      title:getComputedStyle(el.querySelector('.churn-panel-heading')).color,
    }));
    expect(colors).toEqual({
      surface:'rgb(14, 16, 19)',border:'rgb(40, 42, 45)',title:'rgb(183, 183, 183)'});
    // Figma 4:2: margens internas medidas no frame mestre.
    if((size.width===1366||size.width===1024) && size.height===768){
      near(btn.left,36,'Figma: início do formulário',2);
      near(btn.right,354,'Figma: fim do formulário',2);
      near(btn.width,318,'Figma: largura do formulário',2);
      near(tenure.top,161,'Figma: topo do primeiro campo',4);
      near(contract.left,218,'Figma: segunda coluna',2);
      near(first.top,88,'Figma: topo dos perfis',2);
      const gender=await measure(fieldGroup(page,'Gênero'));
      near(gender.top,374,'Figma: topo de Gênero',3);
      const senior=await measure(fieldGroup(page,'Pessoa idosa'));
      near(senior.top,452,'Figma: topo de Pessoa idosa',3);
    }
    await ensureNoException(page);
    await screenshot(page,info,'CL-L01-inicial-'+size.width+'x'+size.height);
  });
  test('CL-L02 abas e área útil '+size.width+'x'+size.height,async({page},info)=>{
    await openClient(page,size);
    const btn=await measure(action(page));
    const labels={'Perfil':'Gênero','Conta':'Método de pagamento',
      'Serviços':'Serviço de telefone','Extras':'Streaming de filmes'};
    await expect(tabs(page).getByRole('tab')).toHaveCount(4);
    for(const [name,label] of Object.entries(labels)){
      await tabs(page).getByRole('tab',{name,exact:true}).click();
      await expect(tabs(page).getByRole('tab',{name,exact:true}))
        .toHaveAttribute('aria-selected','true');
      const group=fieldGroup(page,label);
      await expect(group).toBeVisible();
      const rect=await measure(group);
      if(size.width>=700&&size.width<1024){
        expect(rect.left).toBeGreaterThanOrEqual(btn.left-2);
        expect(rect.right).toBeLessThanOrEqual(btn.right+2);
        near(rect.width,(btn.width-16)/2,name+' largura em duas colunas',3);
        if(name==='Perfil'){
          const senior=await measure(fieldGroup(page,'Pessoa idosa'));
          near(rect.top,senior.top,'Perfil alinhamento horizontal',2);
          near(senior.left-rect.right,16,'intervalo das colunas',2);
        }
      }else{
        near(rect.left,btn.left,name+' margem esquerda',2);
        near(rect.right,btn.right,name+' margem direita',2);
      }
      near(rect.height,42,name+' altura',2);
      expect(await fields(page).evaluate(el=>el.scrollWidth-el.clientWidth),
        name+' overflow horizontal').toBeLessThanOrEqual(2);
      await expect(action(page)).toBeVisible();
      await ensureNoException(page);
      if(name==='Perfil'||name==='Serviços')
        await screenshot(page,info,'CL-L02-'+name+'-'+size.width+'x'+size.height);
    }
  });
}
test('CL-L03 tipografia, alinhamento vertical e hover dos seletores',async({page},info)=>{
  await openClient(page,{width:1024,height:768});
  const loaded=await page.evaluate(async()=>{
    await Promise.all([document.fonts.load('400 14px "Familjen Grotesk"'),
      document.fonts.load('600 14px "Familjen Grotesk"')]);
    return Array.from(document.fonts).some(f=>
      f.family.replace(/["']/g,'').trim()==='Familjen Grotesk'&&
      f.status==='loaded'&&f.weight==='400 700');
  });
  expect(loaded,'Fonte Familjen Grotesk não carregada').toBe(true);
  // Uma fonte carregada pode ainda não ser a escolhida para os glifos.
  // Consultar o Chromium, além do CSS computado, para identificar a fonte real.
  const cdp=await page.context().newCDPSession(page);
  const fontEvidence=[];
  try {
    await cdp.send('DOM.enable');
    await cdp.send('CSS.enable');
    const {root}=await cdp.send('DOM.getDocument');
    for(const selector of [
      '.churn-profile-label',
      '.st-key-dashboard-quick-fields [data-testid="stWidgetLabel"] p',
      '.st-key-dashboard-client .churn-panel-heading',
      '.st-key-dashboard-prediction-tabs [role="tab"][aria-selected="true"] p',
      '.st-key-dashboard-prediction-tabs [role="tab"][aria-selected="false"] p',
      '.st-key-dashboard-detail-tabs [role="tab"][aria-selected="true"] p',
      '.st-key-dashboard-detail-tabs [role="tab"][aria-selected="false"] p',
    ]){
      const {nodeId}=await cdp.send('DOM.querySelector',{nodeId:root.nodeId,selector});
      expect(nodeId,selector).toBeGreaterThan(0);
      const {fonts}=await cdp.send('CSS.getPlatformFontsForNode',{nodeId});
      const style=await page.locator(selector).first().evaluate(el=>{
        const s=getComputedStyle(el);
        return {text:el.textContent.trim(),family:s.fontFamily,weight:s.fontWeight,
          size:s.fontSize,lineHeight:s.lineHeight,variation:s.fontVariationSettings};
      });
      fontEvidence.push({selector,...style,fonts});
    }
  } finally {
    await cdp.detach();
  }
  await info.attach('CL-L03-fontes-reais',{body:Buffer.from(JSON.stringify(fontEvidence,null,2)),contentType:'application/json'});
  console.log('CL-L03 fontes reais: '+JSON.stringify(fontEvidence));
  for(const evidence of fontEvidence){
    expect(evidence.fonts.some(f=>f.isCustomFont && /familjen\s*grotesk/i.test(f.familyName)),
      'Fonte efetiva: '+evidence.selector).toBe(true);
    if(evidence.selector.includes('[aria-selected="true"]')){
      expect(evidence.weight,evidence.selector).toBe('600');
      expect(evidence.lineHeight,evidence.selector).toBe('18px');
    }else if(evidence.selector.includes('[aria-selected="false"]')){
      expect(evidence.weight,evidence.selector).toBe('400');
      expect(evidence.lineHeight,evidence.selector).toBe('18px');
    }
  }
  await expect(page.locator('.n3-tenure-field')).toHaveCSS('border-color','rgb(101, 104, 109)');
  await expect(page.locator('[data-testid="stNumberInput"]:has(input[aria-label="Cobrança mensal"]) [data-testid="stNumberInputContainer"]')).toHaveCSS('border-color','rgb(101, 104, 109)');
  const selects=page.locator('.st-key-dashboard-client [data-testid="stSelectbox"]:visible');
  expect(await selects.count()).toBeGreaterThanOrEqual(5);
  for(const el of await selects.all()){
    const geom=await el.evaluate(root=>{
      const lab=root.querySelector('[data-testid="stWidgetLabel"]');
      const title=lab?.querySelector('p'),input=root.querySelector('input[role="combobox"]');
      const group=root.querySelector('[role="group"]');
      if(!lab||!title||!input||!group)return null;
      const a=lab.getBoundingClientRect(),b=title.getBoundingClientRect();
      const c=input.getBoundingClientRect(),d=group.getBoundingClientRect();
      return {labelFont:getComputedStyle(title).fontSize,valueFont:getComputedStyle(input).fontSize,
        labelWeight:getComputedStyle(title).fontWeight,valueWeight:getComputedStyle(input).fontWeight,
        labelLine:getComputedStyle(title).lineHeight,valueLine:getComputedStyle(input).lineHeight,
        labelCenter:b.y+b.height/2-a.y-a.height/2,
        valueCenter:c.y+c.height/2-d.y-d.height/2};
    });
    expect(geom).toBeTruthy();
    expect(geom.labelFont).toBe('15px');expect(geom.valueFont).toBe('14px');
    expect(geom.labelWeight).toBe('400');expect(geom.valueWeight).toBe('400');
    expect(geom.labelLine).toBe('20px');expect(geom.valueLine).toBe('18px');
    expect(Math.abs(geom.labelCenter)).toBeLessThanOrEqual(2);
    expect(Math.abs(geom.valueCenter)).toBeLessThanOrEqual(2);
  }
  const arrow=page.locator('.st-key-dashboard-quick-fields [data-testid="stSelectbox"]')
    .first().getByRole('button',{name:'Open'});
  await expect(arrow).toHaveCSS('background-color','rgb(14, 16, 19)');
  await arrow.hover();
  await expect(arrow).toHaveCSS('background-color','rgb(32, 33, 36)');
  await page.mouse.move(0,0);
  await expect(arrow).toHaveCSS('background-color','rgb(14, 16, 19)');
});
test('CL-L04 abas mantém navegação por teclado e foco visível',async({page})=>{
  await openClient(page,{width:1024,height:768});
  const tab=tabs(page).getByRole('tab',{name:'Serviços'});
  await tab.focus();await expect(tab).toBeFocused();
  const style=await tab.evaluate(el=>({
    outline:getComputedStyle(el).outlineStyle,shadow:getComputedStyle(el).boxShadow}));
  expect(style.outline).toBe('none');
  // A marca de aba selecionada é um sublinhado interno (0px -2px).
  // Procurar "2px 0px 0px" também acusa esse sublinhado legítimo.
  expect(style.shadow).toContain('0px -2px 0px 0px inset');
  expect(style.shadow).not.toContain(' 2px 0px 0px 0px inset');
  expect(style.shadow).not.toContain(' -2px 0px 0px 0px inset');
  await tab.press('Enter');
  await expect(tab).toHaveAttribute('aria-selected','true');
});

// Contratos medidos diretamente nos frames 4:2, 334:10692,
// 334:10945, 334:11198 e 364:54826; as capturas anteriores testavam
// apenas a ausência de overflow e não detectavam as variantes divergentes.
for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I71-R composição de referência '+size.width,async({page},info)=>{
    await openClient(page,size);
    const panel=await measure(client(page)),btn=await measure(action(page));
    const first=await measure(profileCircles(page).first());
    const tenure=await measure(page.locator('.n3-tenure-field'));
    const contract=await measure(fieldGroup(page,'Tipo de contrato'));
    const internet=await measure(fieldGroup(page,'Serviço de internet'));
    const charge=await measure(page.locator('[data-testid="stNumberInput"]:has(input[aria-label="Cobrança mensal"]) [data-testid="stNumberInputContainer"]'));
    const gender=await measure(fieldGroup(page,'Gênero'));
    const narrow=size.width<390,tablet=size.width===768;
    const x=narrow?24:36;
    near(btn.left,x,'margem de referência',2);
    near(btn.right,panel.right-(narrow?12:24),'margem direita',2);
    near(first.width,32,'círculo de perfil',1);
    near(first.height,32,'altura de perfil',1);
    near(first.top,88,'posição dos perfis',2);
    near(tenure.top,161,'primeiro campo',3);
    if(narrow){
      near(tenure.width,272,'tempo em largura integral',2);
      near(charge.width,272,'cobrança em largura integral',2);
      near(contract.top,239,'contrato na segunda linha',3);
      near(internet.top,239,'internet na segunda linha',3);
      near(internet.left-contract.right,16,'intervalo entre categorias',2);
      near(charge.top,317,'cobrança na terceira linha',3);
      near(gender.top,452,'primeiro campo secundário',4);
    }else{
      near(contract.top,161,'contrato na primeira linha',3);
      near(internet.top,239,'internet na segunda linha',3);
      near(charge.top,239,'cobrança na segunda linha',3);
      near(gender.top,374,'primeiro campo secundário',4);
      if(tablet){
        near(tenure.width,340,'largura de coluna tablet',2);
        near(contract.left-tenure.right,16,'intervalo tablet',2);
        near(panel.height,588,'altura do Cliente tablet',6);
      }
    }
    const nav=await measure(page.locator('.st-key-dashboard-prediction-tabs [role="tablist"]'));
    const workspace=await measure(page.locator('.st-key-dashboard-workspace'));
    const status=await measure(page.locator('.n3-status'));
    near(nav.top-workspace.top,33,'posição da navegação',2);
    near(status.top-workspace.top,83,'posição do status',2);
    await screenshot(page,info,'I71-R-inicial-'+size.width);
    await ensureNoException(page);
  });
}
