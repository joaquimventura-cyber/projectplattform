# Usar a plataforma no Windows

Para usar num só computador, sem servidor. Só o assistente de IA precisa de internet. Os dados ficam no ficheiro `dados.sqlite3`
dentro da pasta da plataforma.

## 1. Instalar o Python (uma vez)

1. Abra https://www.python.org/downloads/ e descarregue o Python 3.13 para Windows.
2. Na primeira janela do instalador, marque **"Add python.exe to PATH"** e carregue em **Install Now**.

## 2. Descarregar a plataforma

1. No GitHub, abra o repositório `projectplattform`, carregue em **Code → Download ZIP**.
2. Extraia o ZIP para uma pasta fixa, por exemplo `Documentos\Plataforma`.

## 3. Instalar

Na pasta extraída, faça duplo clique em **`instalar.bat`**. Demora um ou dois minutos e termina com
"Instalação concluída". Se o Windows mostrar "O Windows protegeu o computador", carregue em
**Mais informações → Executar mesmo assim**.

## 4. Abrir

Faça duplo clique em **`iniciar.bat`**. O browser abre sozinho em http://127.0.0.1:8000 assim que a plataforma
estiver pronta (alguns segundos). Se não abrir, veja se a janela preta mostra algum erro. Da primeira vez, carregue em
**Criar conta**: fica como administrador da sua organização. Para desligar, feche a janela preta.

## Ligar o assistente de IA (opcional)

O assistente usa o Claude através da API, que é paga conforme o uso e tem conta própria na Claude Console.

1. Entre em https://platform.claude.com e confirme que a conta tem saldo. O plano Pro do Claude não
   inclui saldo para a API: carrega-se à parte. Nos planos Max, Ultra e Team há créditos
   mensais incluídos: em claude.ai, **Settings → Billing → API credits → Link organization**.
2. Em **Settings → API keys**, crie uma chave e copie-a. Não a envie a ninguém.
3. Feche a plataforma, faça duplo clique em **`configurar_ia.bat`** e cole a chave.
4. Abra a plataforma outra vez com `iniciar.bat` e carregue em **Assistente**, no topo.

A chave fica só no ficheiro `.env` deste computador. As perguntas são enviadas à Anthropic; os dados dos projectos não.

## Cópias de segurança

`copia_seguranca.bat` copia os dados para a pasta `backups`, com a data no nome. Para repor uma cópia, feche a
plataforma e substitua `dados.sqlite3` pela cópia (mudando-lhe o nome para `dados.sqlite3`).

## Actualizar para uma versão nova

1. Faça uma cópia de segurança.
2. Descarregue o ZIP novo e extraia-o **por cima** da pasta actual (os ficheiros `dados.sqlite3` e `.env` não
   vêm no ZIP, por isso mantêm-se).
3. Corra outra vez `instalar.bat`: actualiza as dependências e a base de dados.

## Notas

- Os alertas por e-mail só saem depois de configurar um servidor SMTP no ficheiro `.env` (ver `.env.example`).
  Sem isso, aparecem apenas na janela preta. O envio automático diário (`manage.py enviar_alertas`) pode ser
  agendado no Agendador de Tarefas do Windows.
- A plataforma só é acessível neste computador (127.0.0.1). Para a partilhar com outras pessoas é preciso
  alojá-la num servidor com PostgreSQL.
