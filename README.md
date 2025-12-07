# Simulação de Raios de Luz em torno de um Buraco Negro (2D)

Este projeto cria uma janela com Tkinter (GUI padrão do Python) e simula trajetórias aproximadas de fótons (raios de luz) próximas a um buraco negro de Schwarzschild usando integração numérica em 2D.

## Conceito

Usamos uma aproximação relativística simples integrando as equações de movimento angulares e radiais em coordenadas polares (r, φ) para fótons, considerando um potencial efetivo do espaço-tempo Schwarzschild. É uma visualização educativa, não um integrador científico exato.

## Requisitos

- Python 3.10+
- `numpy` (Tkinter já vem com o Python)

Instale dependências:

```powershell
pip install -r requirements.txt
```

## Como executar

```powershell
python main.py
```

## Controles

- Clique em qualquer lugar para criar um feixe de raios a partir do ponto clicado (múltiplos raios em 360°).
- Teclas:
  - `R`: reinicia trajetórias
  - `SPACE`: pausa/continua
  - `UP/DOWN`: ajusta massa (curvatura)
  - `LEFT/RIGHT`: ajusta velocidade inicial angular

## Observações

- O buraco negro é mostrado como um disco central com raio visual reduzido (metade do horizonte de eventos). Trajetórias que cruzam o horizonte são consideradas "engolidas".
- O sistema usa unidades normalizadas (c=1). Ajuste parâmetros no topo de `main.py`.
