# Notas de protocolo HID - Akko TAC75 HE (3151:502D)

Fontes lidas (somente leitura):
- driver c02a5711.js (classe do dispositivo: sendMsg, comandos de magnetismo)
- driver index.20ce8c5a.js (sendFeature, encodeCmd, vendorSleep, SOCD na linha 421)
- driver V4 index.42f9b42d.js (entrada TAC75 HE e lista de teclas jL)
- monsgeek-akko-linux docs/PROTOCOL.md e docs/CLI.md

Nota: docs/FEATURE_MAP.md nao existe em monsgeek-akko-linux/docs.

Legenda: CONFIRMADO = visto no codigo. INCERTO = nao verificado ou em conflito.

## 1. Transporte HID, checksum e formato de resposta

**Tipo de report:** CONFIRMADO. Feature report (SET_FEATURE / GET_FEATURE), nao output nem input. O codigo procura `reports` com `type === "feature"` (index.20ce8c5a.js, `___sendFeature`, `___getFeature`).

**Report ID:** CONFIRMADO no codigo: vem de `deviceInfo.reports`. Docs dizem ID 0 (PROTOCOL.md linhas 78-100).

**Tamanho:** CONFIRMADO. `sendFeatureReport` usa `reportCount` (padrao 64) e monta `[reportId, ...payload, zeros]`. Total enviado = 1 + 64 = 65 bytes. GET faz o mesmo: `[reportId, 64 zeros]`.

**Bit7 (`u.Bit7` = enum valor 0):** CONFIRMADO. `___encodeCmd`:
- se o buffer tem 9 bytes ou menos, completa com zeros ate 9;
- `byte[7] = 255 - (soma(bytes 0..6) & 0xFF)`.
- Bit8 (usado em LED): `byte[8] = 255 - (soma(bytes 0..7) & 0xFF)`.
- O checksum cai no byte 7 do frame. Docs (PROTOCOL.md 292-302) dizem o mesmo.

**sendMsg(buf, tipo, preDelay=10, modo="none"):** CONFIRMADO. Espera fila livre (`isUsing`, passo de 100 ms), codifica, espera `preDelay` ms (10 ms padrao), envia por `sendFeature`.

**commonMsg(buf, tipo, preDelay=10, readDelay=10):** CONFIRMADO. `sendMsg`, depois `readMsg` (espera 10 ms, le o feature report).

**vendorSleep(t):** CONFIRMADO. Padrao 200 ms no c02a5711.js (`defaultVendorSleepTime=200`) e 100 ms no index.20ce8c5a.js. No win32 o sleep entra em fila; em outras plataformas e um sleep real. Magnetismo usa `vendorSleep(500)` no fim do SET em lote.

**Formato da resposta (comandos normais):** CONFIRMADO. Byte 0 = eco do comando. Payload comeca no byte 1. Ex.: perfil le `e[1]`; versao USB le `e[7]` e `e[8]`.

**Formato da resposta do magnetismo (0xE5):** CONFIRMADO no codigo: sem eco. `_getMulitMagnetismCMD` concatena frames de 64 bytes; se um frame falhar, preenche 64 zeros. Docs (PROTOCOL.md 366-376) dizem o mesmo.

**INCERTO:** se o byte de report ID e removido antes de `readMsg` devolver os dados. O codigo le `e[1]` como payload, o que sugere que nao ha byte extra.

## 2. GET magnetismo (0xE5)

**Funcao:** CONFIRMADO. `_getMulitMagnetismCMD(profileOrArg, sub, pages, preDelay, readDelay)`.

**Request (8 bytes, tipo Bit7):** CONFIRMADO.
- byte 0 = 0xE5
- byte 1 = sub-comando
- byte 2 = 1 (fixo no codigo)
- byte 3 = indice da pagina (0, 1, 2...). Nao e perfil.
- bytes 4-6 = 0
- byte 7 = checksum

**Resposta:** CONFIRMADO. Um frame de 64 bytes por pagina. Sem eco.
- sub 0x00, 0x01, 0x02, 0x03, 0x06, 0x09, 0xFB, 0xFC: valores u16 little-endian, 32 teclas por pagina.
- sub 0x05 (mt_time), 0x07 (key mode), 0x09 (snap): 1 byte por tecla, 64 teclas por pagina.
- sub 0x04 (DKS travel): pares de u16 (4 bytes por tecla), 16 teclas por pagina.
- sub 0x0A (DKS modes): 8 paginas, 4 bytes por tecla.
- sub 0x07 (key mode): 2 paginas, 1 byte por tecla (cobre ate 128 teclas).

**Decodificacao por sub-comando:** CONFIRMADO em `getMultiMagnetismInfo`:
- 0 = travel (atuacao), 4 paginas, u16.
- 1 = liftTravel (release), 4 paginas, u16.
- 2 = firePressTravel, 3 = fireLiftTravel, 4 paginas cada, u16 (so se houver tecla em modo fire).
- 4 = dynamicTravel (DKS), 4 paginas, u16, e 10 = DKS modes, 8 paginas.
- 5 = mt_time, 2 paginas, 1 byte (dividir por 10 para ms).
- 6 = deadZoneTravel, 4 paginas, u16.
- 7 = key modes, 2 paginas, 1 byte (ver secao 6).
- 9 = snap partner, 2 paginas, 1 byte.
- 251 (0xFB) = topDeadZone, 2 paginas, u16 (so se `get支持顶部死区`).
- 252 (0xFC) = switch type, 2 paginas, 1 byte (so se trocavel).

**Unidades:** CONFIRMADO no SET; o GET usa o mesmo valor bruto.
- valor bruto = mm x multiplicador.
- Multiplicador (`get磁轴行程步进倍数`): "0.01mm" = 100; "0.005mm" = 200; "0.001mm" = 1000.
- Existe uma segunda definicao em c02a5711.js com regra por versao do firmware (10, 100 ou 200). Qual vale para o TAC75 HE: INCERTO.
- Teto de curso: `轴体行程最大值 = 3.3` mm (index.20ce8c5a.js). CONFIRMADO no codigo.

**Teclas por pacote:** CONFIRMADO. Uma pagina = 64 bytes. Quantidade de teclas depende do sub (32 para u16, 64 para u8). Total de slots = `defaultMatrix.length / 4`.

**Decodificacao de key mode (sub 7):** CONFIRMADO. Byte por tecla. `bit7` = flag fire. `bits 0-6` = modo:
- 0 normal, 2 dks, 3 mt, 4 tgl_hold, 5 tgl_dots, 7 snap.
- Modos 8 (socd) e 9 (turbo) nao sao decodificados em `_decodeMagnetismKeyModes`. Lacuna.

Docs (PROTOCOL.md 666-675) listam o mesmo layout GET `[0xE5, sub, 0x01, profile, 0, 0, 0, checksum]`. Conflito com o codigo (byte 3 = pagina). Codigo tem prioridade.

## 3. SET magnetismo (0x65)

**Pacote simples (`_sendMagnetismInfoSimpleCMD(sub, keyIndex, isLast, payload)`):** CONFIRMADO.
- byte 0 = 0x65
- byte 1 = sub-comando
- byte 2 = 0
- byte 3 = indice da tecla (indice na matriz de hitbox, 0..127; `setMagnetismInfoSimple` rejeita acima de 127 em c02a5711.js e 31 em index.20ce8c5a.js: INCERTO qual vale)
- byte 4 = 1 se e o ultimo pacote desta tecla, senao 0
- bytes 5-6 = 0
- byte 7 = checksum Bit7
- bytes 8+ = payload

**Byte 5 = hitboxMode:** NAO ENCONTRADO. Contradiz a hipotese. O codigo escreve 0 no byte 5 nos dois formatos (simples e lote). `hitboxMode` aparece so na escolha da matriz (`findHidWithIndexInMatrix`, `_changeAllConfig`), nao no pacote 0x65. Para teclado normal TAC75 HE: nenhum valor e enviado no byte 5.

**Payload por sub-comando (simples):** CONFIRMADO.
- 0 travel, 1 liftTravel, 2 firePress, 3 fireLift, 4 dynamic, 6 deadZone, 251 topDeadZone: u16 LE, valor = mm x multiplicador (`[v & 0xFF, v >> 8]`).
- 5 mt_time: 1 byte = mt_time / 10.
- 7 key mode: 1 byte = modo (secao 2) com bit7 = fire.
- 8 DKS trigger modes: 4 bytes (uma linha de binding por camada de keymatrix).
- 9 snap partner: 1 byte = indice da tecla parceira.
- 252 switch type: 1 byte = codigo do eixo (`_编码轴体`).

**Lote (`setMultiMagnetismInfo`):** CONFIRMADO.
- Para cada sub, monta um buffer de `defaultMatrix.length/4` slots x 2 bytes (u16 LE).
- Quebra em blocos de 56 bytes. Cada pacote:
  - byte 0 = 0x65, byte 1 = sub, byte 2 = 1, byte 3 = indice do bloco, byte 4 = 1 so no ultimo bloco (isLast), bytes 5-7 = 0, byte 7 = checksum, bytes 8-63 = 56 bytes de dados.
- Envia so subs que mudaram em relacao ao ultimo estado (`上一笔的磁轴数据`).
- Ops usados: 0, 1, 2, 3, 6, 4, 5, 9 (SNAPTAP), 251 (topDeadZone), 7 (modo, com flag isLast em parte).

**Paginacao por tecla:** CONFIRMADO. Simples: uma tecla por pacote. Lote: 56 bytes por bloco, isLast so no ultimo bloco de um sub.

## 4. Perfil e camada

**Perfil ativo:** CONFIRMADO.
- SET: 0x04, byte 1 = perfil (0..3). `setCurrentProfile`. Depois `vendorSleep()`.
- GET: 0x84. Resposta: perfil no byte 1.

**Magnetismo por perfil:** INCERTO. O codigo nao manda campo de perfil em 0x65 nem em 0xE5. Byte 3 do GET e pagina; byte 3 do SET e indice da tecla. Docs dizem que o byte 3 do GET e perfil (PROTOCOL.md 666). Conflito. Provavel: magnetismo vale para o perfil ativo, e a troca usa 0x04. Nao confirmado.

**Layer no device table (`layer: 2` do TAC75 HE):** CONFIRMADO. Isto e o numero de layer de keymatrix (index.42f9b42d.js), nao o perfil. Nao confundir.

## 5. Mapa de teclas do TAC75 HE

**Entrada do dispositivo:** CONFIRMADO. index.42f9b42d.js, `vid 12625 (0x3151), pid 20525 (0x502D)`, `name: "ry5088_akko_tac75he_8k_dm"`, `displayName: "TAC75 HE"`, `keyLayout: m.Common83_SG9015`, `layer: 2`, `magnetism: true`.

**Layout:** CONFIRMADO. `Common83_SG9015` aponta para o array `jL` (index.42f9b42d.js). Posicoes 0-based:
- KeyW = 17
- KeyA = 30
- KeyS = 31
- KeyD = 32
- Space = 81

**Ligacao jL -> indice de matriz:** INCERTO. `jL` e a lista de nomes HTML na ordem do layout. O indice do slot em `defaultMatrix` (o que vai no byte 3 do 0x65) vem de `findIndexInDefaultMatrix(hidCode, index)` (c02a5711.js), que converte HID para matriz e acha o bloco. Nao vi a tabela `defaultMatrix` do TAC75 HE. Para o byte 3 real, usar `findIndexInDefaultMatrix` com o HID de W/A/S/D (W = 0x1A, A = 0x04, S = 0x16, D = 0x07 pela tabela HID padrao): isto e hipotese, nao lido no codigo.

**Matriz por modo de hitbox:** CONFIRMADO. `getHitboxMatrixForMode` escolhe entre `defaultSwitchModeMatrix`, `defaultMatrix` (hitboxMode 8), `defaultXboxModeMatrix` (2), `defaultPSModeMatrix` (6), `defaultX360PCMatrix` (10).

## 6. Modos SOCD

**Setter:** CONFIRMADO. `setSocdKeySimple(key, value)`:
1. envia 0x65 sub 7 com `_magnetismModesOptionToNum("socd") = 8` (bit7 = fire);
2. envia 0x65 sub 11 (0x0B) com payload `e` (valor do modo).
- Para a tecla: `findIndexInDefaultMatrix(original, index)`. Se nao achar, retorna false.

**Valores de socdMode:** CONFIRMADO em index.20ce8c5a.js linha 421. O SOCD usa pares de setas do HID:
- 0 = hitBoxArrowUp (HID 16)
- 1 = hitBoxArrowDown (HID 17)
- 2 = hitBoxArrowLeft (HID 18)
- 3 = hitBoxArrowRight (HID 19)
- default = 0

**Significado do modo (ultimo input vence, etc.):** INCERTO. O codigo so grava o valor. Nao achei a logica de firmware.

**Forma do payload:** INCERTO. `setSocdKeySimple` passa `e` direto no array de payload; se `e` nao for array, o payload vira vazio. Verificar o chamador.

**Hitbox SOCD global:** CONFIRMADO. `setCurrentHitboxSocdMode` (0x??, byte 1 = modo) e `getCurrentHitboxSocdMode` (le byte 1). Registro separado do SOCD por tecla.

## 7. Atuacao minima/maxima e RT

**Onde ficam:** CONFIRMADO.
- Atuacao (press): sub 0 (travel), u16 por tecla, GET e SET.
- Release (RT lift): sub 1 (liftTravel), u16.
- Fire press / fire lift: subs 2 e 3.
- Dead zone inferior: sub 6. Dead zone superior: sub 251 (0xFB, firmware >= 1024 ou tipo hitBoxKeyboard).
- DKS: sub 4 (dynamicTravel) e sub 8 / 10 (modos).
- RT (rapid trigger) em si: sub 2 e 3 usam o mesmo mecanismo de fire; modo RT do TAC75 HE nao confirmado.

**Escala:** CONFIRMADO. valor bruto = mm x multiplicador (secao 2). Padrao 0.01 mm = 100.

**Minimo e maximo do eixo:** CONFIRMADO. Maximo do curso 3.3 mm (`轴体行程最大值`). Minimo: nao achei constante. Calibracao (0x1C min, 0x1E max, 0x1B enable) e feita por `_setZuiXiaoXingChengJiaoZhun` e `_setZuiDaXingChengJiaoZhun`; le os valores com `_getJiaoZhunXinXi` (sub 0xFE). Leitura do resultado: INCERTO.

### Lacunas

- Nao li `docs/FEATURE_MAP.md`: arquivo inexistente.
- Byte 5 = hitboxMode: nao existe no codigo; hipotese descartada.
- Perfil no magnetismo: codigo e docs conflitam.
- Multiplicador de escala: duas definicoes, sem certeza qual vale para o TAC75 HE.
- Mapa jL -> slot de `defaultMatrix`: nao confirmado para W/A/S/D.
- Significado dos modos SOCD: nao achado.
- Modos 8 (socd) e 9 (turbo) nao decodificados no GET.
- Formato exato da resposta (byte de report ID): INCERTO.
- Limite de teclas (127 ou 31): duas versoes no codigo.
