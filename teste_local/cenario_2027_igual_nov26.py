"""
Target de 2027 (jan a nov) com TUDO igual a nov/26: malha, rotas, expressas, metas [T], APT, dropoff e fila de nov/26
em todos os meses, e SEM a sazonalidade de 2026 (nada se mexe como o realizado de 2026).

A única coisa que muda de um mês para o outro é o volume do forecast S&OP de 2027 (peso de cada caminho e % Full).
É o mesmo cálculo do cenario_2027_sem_melhorias.py, só sem o passo da sazonalidade.

Uso: python teste_local/cenario_2027_igual_nov26.py   (precisa de dados_reais/pronto, montado pelo RODAR.bat)
Saída: saida/Rodagem 2027 igual nov26.xlsx
"""
from cenario_2027_sem_melhorias import main

if __name__ == "__main__":
    main(sazonalidade=False, nome_saida="Rodagem 2027 igual nov26.xlsx")
