# TAC75 HE: mapa índice de matriz → tecla

Origem: leitura do driver oficial Akko (somente leitura, sem hardware).
Arquivo gerado: `akko/keymap.json` (`{"<tecla>": <índice>}`).

## Evidência

- Modelo: `ry5088_akko_tac75he_8k_dm` (TAC75 HE), `keyLayout: Common83_SG9015`.
  Fonte: bundle `index.42f9b42d.js` do Akko Cloud Driver v4.
- Classe do dispositivo `ry5088_akko_tac75he_8k_dm` → `class B extends s` no módulo
  `69eec1f7.js` (RyExe / V4). O campo `defaultMatrix` é uma lista de 128 blocos
  `[?, ?, hid, ?]`. O índice do bloco é o índice da matriz.
- HID de uso decodificado com a tabela HID padrão (A=0x04 ... RGui=0xE7).
- Um bloco de 4 bytes com `byte0 = 10` (`[10,1,0,0]`, índice 65) não tem HID.
  Não entrou no JSON.

## Validação cruzada (obrigatória)

| Tecla | Índice | Par Snap Tap | Esperado |
|---|---|---|---|
| A | 9 | D = 21 | {9,21} |
| D | 21 | A = 9 | {9,21} |
| W | 14 | S = 15 | {14,15} |
| S | 15 | W = 14 | {14,15} |

Resultado: **consistente**. O `key_mode` do dump (`backups/dump_layer2.json`) tem valor 128
nos índices 9, 14, 15 e 21.

## Cobertura contra o dump

- Dump `subs['0x00'].raw`: 85 posições com travel ≠ 0.
- Matriz: 84 teclas com nome (JSON).
- Índice 65 (`[10,1,0,0]`): tem travel ≠ 0, sem HID. Não está no JSON.
- Todos os 84 índices nomeados têm travel ≠ 0 no dump.

Obs.: a nota anterior falava em ~79 teclas. O dump mostra 85 posições ativas.

## Incerto

- **Índice 65** (`[10,1,0,0]`): provavelmente Fn ou tecla de função do firmware.
  Não confirmado. Não foi mapeado.
- **Nomes de ISO** `NonUsBackslash` (índice 10, HID 0x64) e `NonUsHash` (índice 75, HID 0x32):
  nome pela tabela HID. Não há confirmação visual do layout ANSI/ISO.
- **Teclas de mídia / knob**: o layout Common83 tem entradas `[3,0,226|233|234,0]`
  (mute/volume). Não aparecem no dump de travel. Não foram incluídas.
- Nomes de tecla seguem a tabela HID e não o rótulo impresso. Ex.: `LGui` = tecla Win.
- `RAlt` (índice 59) veio de HID 230. Não há confirmação física.
- Os blocos da matriz vêm de uma classe de dispositivo. Não foram comparados com o
  `defaultMatrix` genérico do módulo `85e74870.js`, que tem outro arranjo (A=8).
  A classe do TAC75 HE é a que bate com os fatos medidos.

## Como validar

```
python -I <verify.py>   # JSON válido, W/A/S/D nos índices {9,14,15,21} sem repetir
```
