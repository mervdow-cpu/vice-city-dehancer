# Otimizador de arquivos do GTA Vice City

[English](README.md) · [Português](LEIA-ME.md) · [Español](README.es.md)

Gere um pacote mais leve a partir da sua instalação do GTA Vice City clássico de PC. O programa grava os resultados em uma pasta nova e preserva a instalação de origem.

## Requisitos e uso

Você precisa de Python 3, Pillow 12.3 ou superior com suporte a DDS e FFmpeg com o codificador `libmp3lame` para processar o áudio.

Na pasta que contém `otimizar.py`, execute o comando abaixo com seus próprios caminhos. A pasta de saída deve ser nova e a pasta acima dela já deve existir.

```sh
python -m pip install "Pillow>=12.3"
python otimizar.py "/caminho/para/GTA Vice City" "./arquivos-otimizados"
```

Com o jogo fechado, copie o conteúdo da saída sobre uma segunda cópia do jogo. Substitua `models/gta3.img` e `models/gta3.dir` juntos. Faça o mesmo com `Audio/sfx.RAW` e `Audio/sfx.SDT`.

## Perfil padrão

- **Texturas** — Limita o maior lado a 32 pixels e gera mipmaps até 1×1. O radar, os ícones das armas, as cutscenes e os personagens da história identificados mantêm suas texturas originais.
- **Música e diálogos** — Codifica MP3 e ADF a 48 kb/s e WAV em IMA ADPCM a até 11.025 Hz. O programa mantém o arquivo de origem se a conversão gerar um arquivo de tamanho igual ou maior.
- **Efeitos sonoros** — Mantém PCM de 16 bits e limita os efeitos reamostrados a 11.025 Hz, ajustando os pontos de repetição. As amostras selecionadas de motores de carros e motos, `CarRev.wav` e `BikeRev.wav` mantêm o áudio original.
- **Vídeos de abertura** — Codifica o áudio em MP2 a 64 kb/s e copia a trilha de vídeo.

Use `--mode textures` para processar só as texturas, `--mode audio` para processar só o áudio ou `--texture-size 16` para reduzir ainda mais a resolução. Execute `python otimizar.py --help` para ver todas as opções.

Por padrão, o banco de efeitos mantém as posições originais das amostras e o tamanho lógico do arquivo. A opção `--compact-sfx` remove os espaços vazios e recalcula essas posições. Teste essa opção no motor de destino antes de usá-la.
