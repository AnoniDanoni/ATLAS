# ATLAS

O ATLAS (Atualization Library Automatic) é um verificador de arquivos desatualizados e novos, onde verifica a pasta selecionada e indica se a entrada (arquivos Revit ou DWG)
está mais recente do que a saída (arquivos IFC ou NWC).

A verificação é importante para a atualização de projetos, onde são sempre anexados novos arquivos ao modelo 3D, podendo ser tanto algum arquivo corrigido ou ajustado,
quanto um arquivo novo.

Após realizar a verificação da pasta, o ATLAS te dá um relatório dos arquivos que estão desatualizados ou novos, juntamente com o caminho clicável, para facilitar o processo
de ida até a pasta desejada.

## Revit

- **Abrir Revit** seleciona uma versão instalada. Use **Procurar** se o executável estiver em outra pasta.
- Após verificar as pastas, clique em **Atualizar** ou **Atualizar no Revit** no relatório. Escolha **Novos**, **Desatualizados** ou **Ambos** e selecione a versão e o comando Cloven.
- O formato automático usa as saídas de cada pasta. Os comandos NWC, DWG e IFC processam as pastas mapeadas para o formato correspondente. **Salvar RVT desanexado** pede uma pasta para as cópias.

O fluxo de atualização requer o ClovenRevit da versão escolhida, instalado em `%APPDATA%\Autodesk\Revit\Addins`. Os resultados ficam em `%LOCALAPPDATA%\Atlas\logs`.

<img width="617" height="313" alt="image" src="https://github.com/user-attachments/assets/68f788da-4b1d-4b3b-8c33-253c6b96d197" />
<img width="344" height="235" alt="image" src="https://github.com/user-attachments/assets/37d0a2e7-5e44-40a3-b8a9-997edbe32837" />
<img width="1116" height="871" alt="image" src="https://github.com/user-attachments/assets/8f63970a-2cb6-453e-88d1-678070dd9504" />
