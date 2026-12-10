"""Histórico de cálculo: o passo a passo de cada dimensionamento, com fórmulas e valores.

Cada função recebe os dados de entrada e o resultado do `calculo` e devolve as
etapas na ordem do cálculo. Os valores intermediários são refeitos com as mesmas
funções do `calculo`, e os finais vêm do próprio resultado, para que o histórico
nunca mostre um número diferente da tela.
"""
from .base import Etapa, Passo, texto_historico

__all__ = ["Etapa", "Passo", "texto_historico"]
