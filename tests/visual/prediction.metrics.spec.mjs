import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I79 métricas conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const tabs=page.locator('.st-key-dashboard-prediction-tabs');
    await tabs.getByRole('tab',{name:'Métricas',exact:true}).click();
    const root=page.locator('.n3-metrics');
    await root.locator('.n3-metrics-header').scrollIntoViewIfNeeded();
    await expect(root.locator('.n3-metrics-header h3')).toHaveText('Avaliação dos modelos');
    await expect(root.locator('.n3-metrics-header .n3-history-note')).toHaveCount(0);
    const desktop=size.width>=1366,r=await measure(root);
    const testGroup=root.locator('.n3-metrics-test'),cv=root.locator('.n3-metrics-cv'),matrix=root.locator('.n3-metrics-matrix');
    const groups=await Promise.all([testGroup,cv,matrix].map(measure));
    const summary=await measure(root.locator('.n3-metrics-summary'));
    const tableGeometry=await root.locator('.n3-metrics-table').evaluateAll(tables=>tables.map(t=>({
      height:t.getBoundingClientRect().height,
      head:t.tHead.getBoundingClientRect().height,
      rows:Array.from(t.tBodies[0].rows,tr=>({height:tr.getBoundingClientRect().height,
        cells:Array.from(tr.cells,c=>({width:c.getBoundingClientRect().width,height:c.getBoundingClientRect().height}))}))
    })));
    const headings=await root.locator('.n3-metrics-group h4.n3-metrics-section').evaluateAll(nodes=>nodes.map(el=>{
      const s=getComputedStyle(el);
      return {text:el.textContent,height:el.getBoundingClientRect().height,paddingTop:s.paddingTop,paddingBottom:s.paddingBottom,boxSizing:s.boxSizing,lineHeight:s.lineHeight};
    }));
    await info.attach('I79-geometria-'+size.width,{body:JSON.stringify({root:r,groups,summary,tables:tableGeometry,headings},null,2),contentType:'application/json'});
    expect(headings).toHaveLength(2);
    for(const heading of headings){
      near(heading.height,desktop?24:18,'altura do título '+heading.text,1);
      expect(heading.paddingTop).toBe('0px');
      expect(heading.paddingBottom).toBe('0px');
      expect(heading.lineHeight).toBe('18px');
    }
    near(r.width,({1366:932,1024:590,768:712,390:334,320:280})[size.width],'largura',2);
    near(groups[0].height,desktop?206:290,'teste reservado',2);
    near(groups[1].height,desktop?102:size.width===320?133:size.width===390?116:99,'validação cruzada',2);
    near(groups[2].height,desktop?168:218,'matriz',2);
    near(groups[1].top-groups[0].bottom,25,'intervalo com divisor',1);
    near(groups[2].top-groups[1].bottom,25,'intervalo com divisor',1);
    near(summary.top-groups[2].bottom,25,'intervalo síntese',1);
    const tables=root.locator('.n3-metrics-table');
    await expect(tables).toHaveCount(3);
    await expect(tables.locator('tbody td')).toHaveText(Array(20).fill('—'));
    near(tableGeometry[0].head,desktop?32:46,'cabeçalho visível',1);
    near(tableGeometry[1].head,0,'cabeçalho CV sem altura visual',1);
    near(tableGeometry[2].head,0,'cabeçalho matriz sem altura visual',1);
    for(const [index,table] of tableGeometry.entries()){
      for(const [rowIndex,row] of table.rows.entries()){
        near(row.height,(desktop?34:48)+(index===0&&rowIndex<4?1:0),'altura da linha '+index+'/'+rowIndex,1);
      }
    }
    for(const table of [cv,matrix]){
      await expect(table.locator('thead th')).toHaveText(['Indicador','Referência','Seleção genética']);
    }
    if(desktop){
      const panel=tabs.getByRole('tabpanel',{name:'Métricas',exact:true});
      const visibility=await panel.evaluate(el=>{
        el.scrollTop=0;
        const summary=el.querySelector('.n3-metrics-summary').getBoundingClientRect();
        const ancestors=[];
        for(let node=el;node&&node.closest('.st-key-dashboard-workspace');node=node.parentElement){
          const rect=node.getBoundingClientRect(),style=getComputedStyle(node);
          ancestors.push({name:node.getAttribute('data-testid'),top:rect.top,bottom:rect.bottom,
            overflowY:style.overflowY,clientHeight:node.clientHeight,scrollHeight:node.scrollHeight});
        }
        return {distance:el.scrollHeight-el.clientHeight,summaryBottom:summary.bottom,ancestors};
      });
      await info.attach('I79-visibilidade-desktop',{body:JSON.stringify(visibility,null,2),contentType:'application/json'});
      expect(visibility.distance,'rolagem desnecessária em desktop').toBeLessThanOrEqual(1);
      for(const ancestor of visibility.ancestors.filter(a=>['hidden','auto','scroll','clip'].includes(a.overflowY))){
        expect(visibility.summaryBottom,'síntese dentro do recorte '+ancestor.name).toBeLessThanOrEqual(ancestor.bottom+1);
      }
      await expect(root.locator('.n3-metrics-summary')).toBeInViewport({ratio:1});
    }
    for(const table of await tables.all()){
      const first=table.locator('tbody tr').first(),cells=await first.locator('td').all();
      near((await measure(cells[0])).width,desktop?220:78,'coluna referência',1);
      near((await measure(cells[1])).width,desktop?220:92,'coluna genética',1);
      await expect(cells[0]).toHaveCSS('font-size','16px');
      await expect(cells[0]).toHaveCSS('text-align','right');
      await expect(first.locator('th')).toHaveCSS('font-size',desktop?'16px':'14px');
      expect(await table.evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(1);
    }
    await expect(root.locator('.n3-metrics-divider')).toHaveCount(4);
    await expect(root.locator('.n3-metrics-summary')).toHaveCSS('background-color','rgb(32, 33, 36)');
    await screenshot(page,info,'I79-inicial-'+size.width);
    await root.locator('.n3-metrics-summary').scrollIntoViewIfNeeded();
    await screenshot(page,info,'I79-sintese-'+size.width);
    await ensureNoException(page);
  });
}
