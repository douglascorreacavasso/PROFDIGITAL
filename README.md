# PROFDIGITAL — Estúdio de aulas digitais 0.1.0
P07 do Caderno Design e Código (27/12/2026). Aplicativo desktop local Python/PyQt6; identidade visual do caderno CROMAVÉU, sem substituir o RIP Modo Aula. Evidência antes da publicação.

![Ícone original](assets/P07-ICON.png)

## Abrir
Windows: duplo clique em ABRIR-PROFDIGITAL.bat, com Python 3.10+ e dependências do requirements.txt instaladas. Neste PC Python 3.14, Qt 6.10.0 e Pillow 12.1.1 foram verificados. FFmpeg e FFprobe disponíveis são usados para MP4; material sem vídeo funciona sem eles. Não instala nada automaticamente. Para outra máquina, use ambiente Python próprio e instale requirements.txt após revisão das licenças. PyQt6 pode exigir licença GPL/comercial; não se promete compatibilidade de distribuição até decisão do autor. Nenhum motor/binário de terceiros incluído.

## Fluxo
1. Biblioteca: nova aula, assunto, passos, legenda até 200 caracteres, duração 1–120s, resultado esperado. Ordenar/remover e salvar.
2. Demonstração: importar captura de ação realmente observada com direito confirmado; ou capturar somente a aba própria com confirmação. Dois cliques desenham seta dentro da imagem, até 20 por passo. Conferir resultado e assinalar observado.
3. Editor: escolher passo na timeline, vincular narração WAV PCM autorizada (de ORFEU ou outra origem), perguntas com alternativas e revisão. A narração não pode ultrapassar o passo.
4. Exportação: revisar todos os passos; aprovação é vinculada ao hash. MP4, imagens anotadas, SRT, WebVTT, material HTML, metadados JSON e recibo com hashes. Exportação não sobrescreve pasta anterior nem faz upload.

## Limites honestos
Esta entrega funcional 0.1.0 **não é** automação universal de outros programas: demonstração externa é manual/importada; não executa ações em ferramentas de terceiros, não grava a tela inteira, não captura câmera/microfone, não clona voz e não sintetiza narração. Vídeo gerado é sequência temporal de capturas com voz WAV opcional, não gravação contínua. Ações externas automatizadas, vídeo contínuo arbitrário, síntese ORFEU vinculada por API, revisão espaçada automática, capítulos avançados, publicações e instalador assinado estão pendentes. Nenhuma integração runtime com RIP/MNEMOS/CCS/PLAYER foi alegada. Sem treinamento de modelo, sem transmissão de conteúdo. Teste em fixture sintética e Windows Qt com janela não exibida, não prova uso por terceiros nem sucesso pedagógico.

## QA
`python -m unittest discover -s tests -p "test_*.py" -v` e `python -c "import runpy;runpy.run_path('tests/smoke_ui.py',run_name='__main__')"`. Provas em provas/ (4 capturas reais de widgets, sem dados pessoais). Manifesto SHA-256 em MANIFESTO.json. A pasta dados/ surge apenas ao abrir e é excluída do Git.

[Arquitetura](documentos/ARQUITETURA.md) · [Homologação](documentos/HOMOLOGACAO.md) · [Aprendizado e referências](documentos/APRENDIZADO.md)

