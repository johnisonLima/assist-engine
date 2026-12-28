def main() -> None:
    # O fluxo é montado por composition_root.compose_application, mas nenhum
    # canal de entrada está implementado para fornecer mensagens.
    raise SystemExit(
        "O Assist Engine ainda não possui um canal de entrada para receber "
        "mensagens. Para executar o fluxo completo com a OpenAI, consulte a seção "
        "'Execução e testes' do README.md."
    )


if __name__ == "__main__":
    main()
