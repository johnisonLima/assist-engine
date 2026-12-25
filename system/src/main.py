def main() -> None:
    # O Orchestrator exige um Decision Engine, ainda não implementado. A ADR-026
    # restringe o seletor substituto aos testes, por isso não há um aqui.
    raise SystemExit(
        "O Assist Engine ainda não possui um Decision Engine para selecionar o "
        "Executor. Para executar o fluxo completo com a OpenAI, consulte a seção "
        "'Execução e testes' do README.md."
    )


if __name__ == "__main__":
    main()
