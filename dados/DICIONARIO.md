# Dicionário da base (`dados/base.parquet`)

Gerado por `src/preparar.py`; não editar. É o contrato da base: os experimentos leem `dados/atributos.json`.

## Funil

| etapa | linhas |
|---|---:|
| atlas_total | 76,190 |
| anos_2013_2024 | 40,338 |
| somente_fide | 39,891 |
| sem_doencas_infecciosas | 39,649 |
| sem_duplicatas | 39,550 |
| base_final | 39,550 |
| datas_registro_negativas | 6 |
| municipios | 4,825 |
| sem_ibge | 0 |

Valores monetários do Atlas: R$ corrigidos para dez/2022 (IGP-DI). Danos e prejuízos ausentes vêm como 0 na fonte;
"não informado" e "nenhum" não se distinguem. Danos ambientais: faixa -> ponto médio em % (ver `FAIXAS`).

## Colunas

| coluna | grupo | tipo | % ausente | % > 0 | origem / descrição |
|---|---|---|---:|---:|---|
| `protocolo` | identificador | texto | 0.0 |  | Protocolo S2iD (UF-F-IBGE-COBRADE-DATA). Identificador; fora dos atributos (a letra do tipo de documento vaza o alvo). |
| `municipio` | identificador | texto | 0.0 |  | Nome do município. Identificador. |
| `cod_ibge` | identificador | int64 | 0.0 | 100.0 | Código IBGE do município (7 dígitos). Chave da junção com o IBGE; fora dos atributos. |
| `cobrade` | identificador | int64 | 0.0 | 100.0 | Código Cobrade (tipo detalhado). Fora dos atributos: aninhado em `tipologia` (60 códigos). |
| `uf` | categoricos | texto | 0.0 |  | Sigla da UF. |
| `regiao` | categoricos | texto | 0.0 |  | Grande região (determinada pela UF). |
| `tipologia` | categoricos | texto | 0.0 |  | Tipologia do desastre (descricao_tipologia do Atlas). |
| `grupo` | categoricos | texto | 0.0 |  | Grupo do desastre (determinado pela tipologia). |
| `ano` | tempo | int32 | 0.0 | 100.0 | Ano do evento. |
| `mes` | tempo | int32 | 0.0 | 100.0 | Mês do evento (1-12). |
| `dias_ate_registro` | tempo | float64 | 0.0 | 51.4 | Dias entre o evento e o registro do protocolo. Valores negativos (erro de digitação) viraram NaN. |
| `n_setores` | extensao | float64 | 35.1 | 64.9 | Número de setores censitários listados como afetados. NaN = campo vazio no FIDE. |
| `dh_mortos` | danos_humanos | float64 | 0.0 | 1.8 | Atlas: `DH_MORTOS` |
| `dh_feridos` | danos_humanos | float64 | 0.0 | 4.5 | Atlas: `DH_FERIDOS` |
| `dh_enfermos` | danos_humanos | float64 | 0.0 | 3.9 | Atlas: `DH_ENFERMOS` |
| `dh_desabrigados` | danos_humanos | float64 | 0.0 | 13.0 | Atlas: `DH_DESABRIGADOS` |
| `dh_desalojados` | danos_humanos | float64 | 0.0 | 22.4 | Atlas: `DH_DESALOJADOS` |
| `dh_desaparecidos` | danos_humanos | float64 | 0.0 | 0.3 | Atlas: `DH_DESAPARECIDOS` |
| `dh_afetados_seca` | danos_humanos | float64 | 0.0 | 31.8 | Atlas: `DH_AFETADOS_SECA_ESTIAGEM` |
| `dh_outros_afetados` | danos_humanos | float64 | 0.0 | 61.4 | Atlas: `DH_OUTROS AFETADOS` |
| `dh_total` | danos_humanos | float64 | 0.0 | 57.6 | Atlas: `DH_total_danos_humanos_diretos` |
| `dm_hab_danif` | danos_materiais | float64 | 0.0 | 17.4 | Atlas: `DM_Uni Habita Danificadas` |
| `dm_hab_destr` | danos_materiais | float64 | 0.0 | 8.3 | Atlas: `DM_Uni Habita Destruidas` |
| `dm_hab_valor` | danos_materiais | float64 | 0.0 | 21.0 | Atlas: `DM_Uni Habita Valor` |
| `dm_saude_danif` | danos_materiais | float64 | 0.0 | 5.8 | Atlas: `DM_Inst Saúde Danificadas` |
| `dm_saude_destr` | danos_materiais | float64 | 0.0 | 4.7 | Atlas: `DM_Inst Saúde Destruidas` |
| `dm_saude_valor` | danos_materiais | float64 | 0.0 | 6.0 | Atlas: `DM_Inst Saúde Valor` |
| `dm_ensino_danif` | danos_materiais | float64 | 0.0 | 7.0 | Atlas: `DM_Inst Ensino Danificadas` |
| `dm_ensino_destr` | danos_materiais | float64 | 0.0 | 2.0 | Atlas: `DM_Inst Ensino Destruidas` |
| `dm_ensino_valor` | danos_materiais | float64 | 0.0 | 8.7 | Atlas: `DM_Inst Ensino Valor` |
| `dm_servicos_danif` | danos_materiais | float64 | 0.0 | 1.5 | Atlas: `DM_Inst Serviços Danificadas` |
| `dm_servicos_destr` | danos_materiais | float64 | 0.0 | 1.8 | Atlas: `DM_Inst Serviços Destruidas` |
| `dm_servicos_valor` | danos_materiais | float64 | 0.0 | 2.2 | Atlas: `DM_Inst Serviços Valor` |
| `dm_comuni_danif` | danos_materiais | float64 | 0.0 | 4.6 | Atlas: `DM_Inst Comuni Danificadas` |
| `dm_comuni_destr` | danos_materiais | float64 | 0.0 | 1.7 | Atlas: `DM_Inst Comuni Destruidas` |
| `dm_comuni_valor` | danos_materiais | float64 | 0.0 | 6.5 | Atlas: `DM_Inst Comuni Valor` |
| `dm_infra_danif` | danos_materiais | float64 | 0.0 | 16.8 | Atlas: `DM_Obras de Infra Danificadas` |
| `dm_infra_destr` | danos_materiais | float64 | 0.0 | 12.6 | Atlas: `DM_Obras de Infra Destruidas` |
| `dm_infra_valor` | danos_materiais | float64 | 0.0 | 22.7 | Atlas: `DM_Obras de Infra Valor` |
| `dm_total` | danos_materiais | float64 | 0.0 | 31.8 | Atlas: `DM_total_danos_materiais` |
| `pepl_assist_medica` | prejuizos_publicos | float64 | 0.0 | 8.9 | Atlas: `PEPL_Assis_méd e emergên(R$)` |
| `pepl_agua` | prejuizos_publicos | float64 | 0.0 | 33.0 | Atlas: `PEPL_Abast de água pot(R$)` |
| `pepl_esgoto` | prejuizos_publicos | float64 | 0.0 | 7.2 | Atlas: `PEPL_sist de esgotos sanit(R$)` |
| `pepl_lixo` | prejuizos_publicos | float64 | 0.0 | 12.0 | Atlas: `PEPL_Sis limp e rec lixo (R$)` |
| `pepl_pragas` | prejuizos_publicos | float64 | 0.0 | 2.7 | Atlas: `PEPL_Sis cont pragas (R$)` |
| `pepl_energia` | prejuizos_publicos | float64 | 0.0 | 3.2 | Atlas: `PEPL_distrib energia (R$)` |
| `pepl_telecom` | prejuizos_publicos | float64 | 0.0 | 1.4 | Atlas: `PEPL_Telecomunicações (R$)` |
| `pepl_transportes` | prejuizos_publicos | float64 | 0.0 | 13.2 | Atlas: `PEPL_Tran loc/reg/l_curso (R$)` |
| `pepl_combustiveis` | prejuizos_publicos | float64 | 0.0 | 3.1 | Atlas: `PEPL_Distrib combustíveis(R$)` |
| `pepl_seguranca` | prejuizos_publicos | float64 | 0.0 | 2.3 | Atlas: `PEPL_Segurança pública (R$)` |
| `pepl_ensino` | prejuizos_publicos | float64 | 0.0 | 7.4 | Atlas: `PEPL_Ensino (R$)` |
| `pepl_total` | prejuizos_publicos | float64 | 0.0 | 50.7 | Atlas: `PEPL_total_publico` |
| `pepr_agricultura` | prejuizos_privados | float64 | 0.0 | 44.8 | Atlas: `PEPR_Agricultura (R$)` |
| `pepr_pecuaria` | prejuizos_privados | float64 | 0.0 | 37.0 | Atlas: `PEPR_Pecuária (R$)` |
| `pepr_industria` | prejuizos_privados | float64 | 0.0 | 4.7 | Atlas: `PEPR_Indústria (R$)` |
| `pepr_comercio` | prejuizos_privados | float64 | 0.0 | 7.8 | Atlas: `PEPR_Comércio (R$)` |
| `pepr_servicos` | prejuizos_privados | float64 | 0.0 | 7.2 | Atlas: `PEPR_Serviços (R$)` |
| `pepr_total` | prejuizos_privados | float64 | 0.0 | 49.9 | Atlas: `PEPR_total_privado` |
| `pe_total` | prejuizos_privados | float64 | 0.0 | 59.1 | Atlas: `PE_PLePR` |
| `da_agua` | danos_ambientais | float64 | 95.4 | 4.6 | Atlas: `DA_Polui/cont da água` |
| `da_ar` | danos_ambientais | float64 | 97.1 | 2.9 | Atlas: `DA_Polui/cont do ar` |
| `da_solo` | danos_ambientais | float64 | 97.5 | 2.5 | Atlas: `DA_Polui/cont do solo` |
| `da_hidrico` | danos_ambientais | float64 | 92.4 | 7.6 | Atlas: `DA_Dimi/exauri hídrico` |
| `da_incendio` | danos_ambientais | float64 | 94.8 | 5.2 | Atlas: `DA_Incêndi parques/APA's/APP's` |
| `populacao` | ibge | int64 | 0.0 | 100.0 | População residente, Censo 2022 (SIDRA 4714, v. 93). |
| `area_km2` | ibge | float64 | 0.0 | 100.0 | Área do município em km², Censo 2022 (SIDRA 4714, v. 6318). |
| `densidade` | ibge | float64 | 0.0 | 100.0 | Densidade demográfica (hab/km²), Censo 2022 (SIDRA 4714, v. 614). |
| `pib_per_capita` | ibge | float64 | 0.0 | 100.0 | PIB municipal 2022 a preços correntes (SIDRA 5938, v. 37) / população do Censo 2022, em R$. |
| `prejuizo_per_capita` | derivados | float64 | 0.0 | 59.1 | pe_total / populacao (R$ por habitante). |
| `danos_materiais_per_capita` | derivados | float64 | 0.0 | 31.8 | dm_total / populacao (R$ por habitante). |
| `afetados_por_mil` | derivados | float64 | 0.0 | 70.3 | (dh_total + dh_outros_afetados) / populacao × 1000. |
| `prejuizo_sobre_pib` | derivados | float64 | 0.0 | 59.1 | pe_total / PIB municipal (fração do PIB). |
| `reconhecido` | alvo | int64 | 0.0 | 56.4 | ALVO: 1 = reconhecimento federal (SE ou ECP), 0 = só registro. |
