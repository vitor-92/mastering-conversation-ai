# Conversa: pratique conversação com uma IA que roda no seu computador

🇺🇸 [Read in English](README.md)

O Conversa é um tutor de conversação local. Você **fala** em inglês em situações reais (pedir um café, uma entrevista de emprego, a daily do time) com um modelo de linguagem rodando **na sua máquina**, via Ollama, LM Studio ou llama.cpp, e o tutor responde em voz alta com uma voz neural natural. Cada frase recebe correção em português, cada erro vira um cartão de revisão espaçada e cada erro aponta para a lição de gramática que o explica.

O primeiro par de línguas é **inglês para brasileiros**.

> Sem conta, sem nuvem e sem custo de API. Suas conversas não saem do seu computador.

## Como funciona

1. Você escolhe um cenário (8 cenários, do A1 ao B1).
2. Você fala pelo microfone; o **Whisper** transcreve no seu computador (ou você digita). O **agente tutor** responde em personagem, em inglês, ajustado ao seu nível, e a resposta é falada frase a frase com uma voz do **Kokoro** enquanto ainda está sendo gerada.
3. Enquanto você lê, o **agente corretor** analisa sua frase e devolve os erros em JSON validado: a categoria, a correção e uma explicação em português.
4. Cada frase com erro vira um **cartão de revisão** (algoritmo SM-2) e aponta para a **lição** daquele tipo de erro (14 lições).
5. No fim, o **agente de resumo** mostra seus pontos fortes, o que treinar e as lições recomendadas.

## Rodando (Docker)

```bash
# 1. Só para conhecer: modelo demo (regras), sem GPU e sem download
docker compose -f compose.yaml -f compose.demo.yaml up --build

# 2. Para valer, com GPU NVIDIA: sobe o Ollama e baixa o gemma3:4b (~3 GB) na primeira vez
docker compose -f compose.yaml -f compose.gpu.yaml up --build

# 3. Se você já roda Ollama ou LM Studio na sua máquina
docker compose -f compose.yaml -f compose.host-llm.yaml up --build

# 4. Sem GPU, com assinatura do Claude: rode `claude setup-token` e ponha CLAUDE_CODE_OAUTH_TOKEN no .env
docker compose -f compose.yaml -f compose.claude.yaml up --build
```

Depois, abra **http://localhost:8000**.

**Usando o Claude.** Com o Claude Code instalado e logado, `CONVERSA_LLM_PROVIDER=claude_code uv run conversa` (na pasta `backend/`) usa a sua assinatura, sem GPU e sem chave de API. O modelo é escolhido com `CONVERSA_CLAUDE_MODEL` (`opus` por padrão, `sonnet` ou `haiku`). É uma opção para uso pessoal; os detalhes e a observação sobre os termos de uso estão no [ADR 0009](docs/adr/0009-claude-code-provider.md).

### Qual modelo usar

| VRAM | Modelo | Observação |
|---|---|---|
| 4 GB | `gemma3:4b` (padrão), `qwen3:4b`, `llama3.2:3b` | boa conversa, correções razoáveis |
| 8 GB | `qwen3:8b`, `llama3.1:8b` | correções bem melhores |
| 12 GB+ | `gemma3:12b` | melhor qualidade em hardware comum |

Também dá para usar um modelo maior só para as correções: `CONVERSA_CORRECTOR_MODEL=qwen3:8b`.

## Para quem vai olhar o código

- A arquitetura completa e os diagramas estão em [docs/architecture.md](docs/architecture.md). As decisões estão nos [ADRs](docs/adr/README.md).
- Os agentes de IA, tanto os do produto quanto os de desenvolvimento, estão descritos em [docs/agents.md](docs/agents.md).
- O repositório vem pronto para agentes de código: [CLAUDE.md](CLAUDE.md), skills, subagentes e hooks em [.claude/](.claude/).
- Para contribuir, veja [CONTRIBUTING.md](CONTRIBUTING.md).

Licença [MIT](LICENSE).
