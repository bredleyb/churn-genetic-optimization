# Auditoria experimental de robustez

Protocolo adicional, sem alterar os resultados ou os parâmetros do experimento original.

- 1.000 execuções completas com sementes 42–1041.
- Em cada semente, repetir a divisão estratificada de 80/20 e a busca genética original.
- A validação cruzada ocorre somente no desenvolvimento; ambos os modelos são treinados no mesmo desenvolvimento e avaliados no mesmo teste reservado.
- Comparar diferenças pareadas de F1, precisão, recall, acurácia, ROC-AUC e erros. Registrar redução de características, frequência de seleção, aptidão e tempo.
- Sensibilidade: perda absoluta de F1 de 0, 1, 2 e 5 pontos percentuais, isoladamente e junto com redução mínima de 25% das características. Esses limites são exploratórios e não representam custos operacionais conhecidos.

Execução com ambiente virtual ativo:

    python -m scripts.simulate_robustness --runs 1000 --workers 4 --limit 10
    python -m scripts.simulate_robustness --runs 1000 --workers 4

O primeiro comando realiza dez buscas piloto, já integrantes das mil; o segundo completa as restantes. Cada resultado é gravado atomicamente por semente. Repetir o mesmo comando retoma o protocolo, desde que a revisão, o CSV e as versões permaneçam idênticos. A pasta results/simulacoes_robustez contém manifesto e registros completos; results/simulacoes-para-revisao.zip contém resumo, CSV e histórico de cada semente. O arquivo bruto não é incluído.

A sobreposição entre divisões impede tratar as mil execuções como mil amostras independentes da população. Resultados parciais devem ser identificados como tais. Superioridade sobre seleção aleatória ou outros métodos de seleção de características exigiria um comparador adicional com orçamento equivalente de avaliações; validação externa e custos de negócio também permanecem necessários.
