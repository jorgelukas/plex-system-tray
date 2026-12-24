# Plex System Tray

Controle o Plex Media Server local pela bandeja do KDE Plasma. O ícone mostra o estado do serviço e abre o Plex Web com um clique. Clique com o botão direito para iniciar ou desligar o servidor, solicitar uma varredura de todas as bibliotecas ou sair apenas da bandeja.

## Instalação no Fedora KDE

Requer Python 3 com PySide6, systemd, Polkit e o Plex Media Server instalado como serviço `plexmediaserver.service`. Na pasta do projeto, execute como usuário normal:

```sh
./install.sh
/usr/bin/python3 tray.py
```

O instalador cria um atalho no menu de aplicativos e outro para iniciar a bandeja ao entrar na sessão gráfica. Mantenha a pasta no mesmo local ou execute o instalador novamente após movê-la. A inicialização do servidor é independente.

## Autenticação

O KDE pode pedir autorização para controlar o serviço. Na primeira varredura, o aplicativo usa `pkexec` como usuário `plex` para ler o token em `/var/lib/plexmediaserver/Library/Application Support/Plex Media Server/Preferences.xml`. O token fica na memória do aplicativo e segue apenas para o servidor local em `127.0.0.1:32400`. A confirmação indica que o servidor recebeu a solicitação. Acompanhe o progresso no Plex Web.

## Remoção

Selecione **Sair da bandeja** e remova os atalhos:

```sh
rm -f ~/.config/autostart/plex-tray.desktop ~/.local/share/applications/plex-tray.desktop
```

Projeto independente, sem vínculo oficial com a Plex.
