import {test,expect} from '@playwright/test';
import {openClient,measure,near,screenshot,ensureNoException} from './client.helpers.mjs';

for(const size of [{width:1366,height:768},{width:1024,height:768},{width:768,height:1024},{width:390,height:844},{width:320,height:720}]){
  test('I74 gráfico conforme Figma '+size.width,async({page},info)=>{
    await openClient(page,size);
    const chart=page.locator('.churn-chart');
    await chart.scrollIntoViewIfNeeded();
    const r=await measure(chart),title=await measure(chart.locator('h3')),
      legend=await measure(chart.locator('.n3-chart-legend')),
      plot=await measure(chart.locator('.churn-chart-plot')),
      svg=await measure(chart.locator('.churn-chart-svg')),
      axis=await measure(chart.locator('.churn-chart-axis-x'));
    const desktop=size.width>=1366;
    near(r.height,desktop?173:196,'altura do gráfico',1);
    near(title.left-r.left,desktop?20:21,'inset título',1);
    near(title.top-r.top,desktop?11:12,'topo título',1);
    near(legend.top-r.top,desktop?12.5:38,'topo legenda',1);
    if(!desktop)near(legend.left-r.left,21,'legenda à esquerda',1);
    else near(r.right-legend.right,20,'legenda à direita',1);
    near(plot.top-r.top,desktop?38:62,'área de desenho',1);
    near(plot.height,124,'altura área de desenho',1);
    near(svg.left-r.left,desktop?50:51,'origem das coordenadas',1);
    near(svg.height,86.2,'intervalo da escala',1);
    near(axis.top-r.top,desktop?147:171,'rótulos gerações',1);
    await expect(chart).toHaveCSS('background-color','rgb(14, 16, 19)');
    await expect(chart).toHaveCSS('border-color','rgb(40, 42, 45)');
    await expect(chart.locator('h3')).toHaveText('Desempenho por geração');
    await expect(chart.locator('.n3-history-note')).toHaveCount(0);
    await expect(chart.locator('.churn-chart-grid line')).toHaveCount(7);
    await expect(chart.locator('.n3-chart-grid-vertical')).toHaveCount(4);
    await expect(chart.locator('.churn-chart-axis-x span')).toHaveText(['1','5','10','15']);
    await expect(chart.locator('.churn-chart-axis-y span')).toHaveText(['0,62','0,59','0,56']);
    const horizontal=chart.locator('.churn-chart-grid line:not(.n3-chart-grid-vertical)');
    await expect(horizontal).toHaveCount(3);
    for(const [i,y] of ['0','120','240'].entries()){
      await expect(horizontal.nth(i)).toHaveAttribute('y1',y);
      await expect(horizontal.nth(i)).toHaveAttribute('y2',y);
    }
    const positions=await chart.locator('.churn-chart-axis-y span').evaluateAll(nodes=>nodes.map(n=>n.style.top));
    expect(positions).toEqual(['0%','50%','100%']);
    await expect(chart.locator('.churn-chart-line')).toHaveCount(0);
    await expect(chart.locator('.n3-chart-point')).toHaveCount(0);
    await info.attach('I74-grafico-'+size.width,{body:await chart.screenshot({animations:'disabled'}),contentType:'image/png'});
    await screenshot(page,info,'I74-contexto-'+size.width);
    await ensureNoException(page);
  });
}
