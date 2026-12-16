# PYProg

Programação de rádios Baofeng, Icom e Retevis, em português, para Windows.

## Sobre

O PYProg programa canais, zonas, ajustes e imagem de abertura de rádios Baofeng (UV-17 Pro GPS, UV-21 Pro V2 e UV-5R), do Icom IC-2730A e do Retevis RT3S GPS. A interface é em português, e os canais podem ser organizados, copiados e conferidos antes de gravar no rádio. Nos rádios Baofeng, é possível bloquear ou liberar o TX por faixa de frequência, com faixas configuráveis.

A busca de repetidoras consulta a base da RepeaterBook e está disponível para os rádios Baofeng e para o Icom IC-2730A. Para usá-la, é preciso criar uma conta na RepeaterBook e gerar um token para o PYProg. O programa mostra as instruções para isso, e a lista encontrada pode ser exportada em PDF.

Data courtesy of [RepeaterBook.com](https://www.repeaterbook.com/).

## Downloads

Os instaladores estão na área [Releases](https://github.com/pyprogbr/PYProg/releases).

* `Instalar_PYProg_1_0_3_beta.exe` (Windows 8.1, 10 e 11)
* `Windows7_Instalar_PYProg_1_0_3_beta.exe` (Windows 7 e 8)

## Requisitos

* Windows 7, 8, 8.1, 10 ou 11 (há um instalador para Windows 7 e 8, e outro para 8.1, 10 e 11).
* Cabo de programação do modelo do seu rádio.

## Compilar a partir do código-fonte

O código-fonte está nesta pasta. Para compilar no Windows, use o `instalador/compilar.bat`, que exige Python 3.12 (com o Python no PATH) e Inno Setup 6.

## Aviso

Esta é uma versão de testes (beta). Leia o rádio antes de gravar, confira a programação e guarde uma cópia do arquivo. O uso é de responsabilidade exclusiva do usuário, que deve observar as normas da Anatel.

As vozes são geradas por um serviço on-line de terceiros, sujeito aos termos desse serviço.

## Projeto

O PYProg é um projeto independente, sem vínculo com fabricantes de rádios. Ele usa código do projeto [CHIRP](https://chirp.danplanet.com/), distribuído sob a licença GNU GPL 3.

Site: [pyprogbr.blogspot.com](https://pyprogbr.blogspot.com/)

As marcas citadas (Baofeng, Icom, Retevis, RepeaterBook) pertencem aos seus respectivos donos.
