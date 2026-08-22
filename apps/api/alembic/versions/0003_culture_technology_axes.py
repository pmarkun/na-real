"""Move existing commitments into Cultura and Tecnologia axes.

Revision ID: 0003_culture_technology_axes
Revises: 0002_commitment_extraction_version
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0003_culture_technology_axes"
down_revision: str | None = "0002_commitment_extraction_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MIGRATION_ACTOR = "alembic-0003-culture-technology"
MIGRATION_ACTION = "migrate_policy_axis"
EXPECTED_COUNTS = {"cultura": 66, "tecnologia": 202}

TARGETS: dict[tuple[str, str, str], list[str]] = {
    ("cultura", "ampliacao_acervo_mec_livros", "Ampliação do Acervo do MEC Livros"): [
        "0ec24928-d38a-445f-b1d5-bfc2ff481e66",
        "12f2fcb4-c706-4cbc-9425-233eaad2a04d",
        "a0da5d86-b22b-4907-99b3-a679ff0eaf55",
        "e500bcd2-7f1b-4bfb-aff0-55a7b0404c06",
    ],
    (
        "cultura",
        "aperfeicoamento_leis_incentivo",
        "Aperfeiçoamento das Leis de Incentivo à Cultura",
    ): [
        "4743661a-c76a-49c6-87ed-18a43ccd46a4",
        "710f5f16-6c8d-40d1-92c6-6bc16ed9958b",
        "83666003-f472-4c39-84c6-f6b4aa15484f",
        "87da9db6-ab9a-454c-a0f8-b29d7d8bf756",
        "8d99cab7-fe25-4d6c-aefc-4ff88f3c249d",
        "94fea607-c185-4a38-8821-e4dd7e4c0c35",
        "de74fcf5-f944-4fea-91cd-bd927e7aa73c",
        "f54022d9-3426-4942-a1d2-bbac3810895a",
        "fdb2f0de-9522-484b-ae8d-ec6b8c6573c5",
    ],
    ("cultura", "autonomia_cultural_federativa", "Autonomia Cultural de Estados e Municípios"): [
        "3bf0c1e4-1023-42d3-9563-f1dcc029d741",
        "e2ff2963-43b2-49d2-9543-a57aac39d17e",
    ],
    (
        "cultura",
        "capacitacao_empreendedores_culturais",
        "Capacitação de Empreendedores Culturais",
    ): [
        "0afb766b-8a25-47f8-a160-37b296850e57",
        "0f4fad69-1e1e-47a9-9094-828e63e6cad7",
        "4ff8ec58-c72e-4e8e-9d72-b780f182b4ee",
        "e3dd73ce-46c0-455f-8d53-5de8c0de6541",
    ],
    ("cultura", "consolidacao_pontos_cultura", "Consolidação dos Pontos de Cultura"): [
        "e837df98-12ed-43b3-b137-db8b7020dc51"
    ],
    (
        "cultura",
        "cultura_desenvolvimento_economico",
        "Cultura como Vetor de Desenvolvimento Econômico",
    ): [
        "185072a6-c9f7-4c6b-baf7-ecaa865bcf40",
        "45621140-badf-46ee-b48a-062c3fbe2268",
        "83144c84-b91a-4d53-b078-2accda4c538f",
        "83e27d2c-e49f-41c2-83c3-2f8ea13d22b8",
        "beae8feb-d648-42c8-af48-7fa7f8e06955",
        "c3f592ab-5759-4197-812a-37b5af04bc35",
    ],
    ("cultura", "cultura_digital", "Criação e Difusão na Cultura Digital"): [
        "31d65c7b-13f4-4722-a5a2-f031bb9f699e"
    ],
    (
        "cultura",
        "desconcentracao_regional_cultural",
        "Desconcentração Regional e Diversidade Cultural",
    ): ["ba27067a-7957-4335-8035-fe9117d7666f"],
    (
        "cultura",
        "diplomacia_internacionalizacao_cultural",
        "Diplomacia Cultural e Internacionalização",
    ): [
        "6e653e1f-eabc-458b-a43a-44d96b81afe4",
        "997137f0-1c56-48f9-95e3-76d4159c75d4",
        "cb8c92c2-3b29-41f8-bb33-eead29104aa9",
        "cc8f8a8e-cedb-41cc-9334-b5dbecaf072e",
    ],
    ("cultura", "financiamento_cultural_regional", "Financiamento Cultural Regional"): [
        "2e872c0c-f344-45fc-bdc2-eac099917e39",
        "6cb5cb71-3492-4693-8346-5766c1dd2ef1",
    ],
    (
        "cultura",
        "fomento_circulacao_artistica",
        "Fomento a Programas de Circulação e Mobilidade Artística",
    ): ["f9649805-0695-4932-a027-5789a21f83a4"],
    (
        "cultura",
        "fomento_infraestrutura_periferias",
        "Fomento à Infraestrutura Cultural em Periferias",
    ): ["33f48ea7-70ac-4fd1-baba-d1b8141f60bc", "b185cbfb-6394-4312-87d5-73656aa2c1c9"],
    (
        "cultura",
        "fomento_producao_cultural_juventudes",
        "Fomento à Produção Cultural das Juventudes",
    ): ["cf1e234e-2acb-46a0-8122-3a4d2ca3f17d", "ea9f33ce-7500-460e-aa2e-3a80ce3a6923"],
    (
        "cultura",
        "fortalecimento_iniciativas_comunitarias",
        "Fortalecimento de Iniciativas Culturais Comunitárias",
    ): ["57d2417f-95f3-4ed8-93c7-8fc8145d0dc8"],
    (
        "cultura",
        "fortalecimento_participacao_social",
        "Fortalecimento da Participação Social na Cultura",
    ): [
        "131907b5-cc89-46c9-8c89-b3614c97522e",
        "3b8c5c7e-5eb5-4c04-a9eb-4917e834afb9",
        "579a6b36-4c7c-4109-99f1-51dfc27b40bf",
        "723041c3-0365-4b06-94f0-1986fd4f1a09",
    ],
    (
        "cultura",
        "governanca_instituicoes_culturais",
        "Governança e Gestão de Instituições Culturais Federais",
    ): ["016bda64-6299-4871-9a55-cd1d7b25489e", "cebe6724-5cb5-44fd-9011-567fbd0f90f5"],
    ("cultura", "governanca_politicas_audiovisual", "Governança das Políticas do Audiovisual"): [
        "b1f6f76d-256b-44ba-8275-c092f2e4a50a",
        "e2a7f6f5-0adf-4263-b0c2-bdd914472c33",
    ],
    ("cultura", "integracao_cultura_educacao", "Integração Cultura e Educação"): [
        "397117bc-7b91-4562-ba11-2ffdde5054b6",
        "5040d7f0-4e59-487d-b947-4a8bca4d12ac",
        "77b88b46-5a36-4bf2-8eaa-856d279fa963",
        "9254063a-fe99-4e0d-8ab6-c0f3cf2dc0c2",
        "cb46f4a1-8b71-4981-99b9-b0d33523122c",
        "ffc7ce9f-4922-44ea-a79a-500e25b70cbe",
    ],
    (
        "cultura",
        "investimentos_equipamentos_culturais",
        "Investimentos em Equipamentos Culturais",
    ): [
        "18cae0f7-3410-41c7-b16f-89938df65b31",
        "22269942-76c8-4ead-b81f-b1914f69820c",
        "b1fc3f45-3b92-40da-b65c-319674ff7dc9",
    ],
    ("cultura", "parcerias_privadas_cultura", "Parcerias Privadas e Terceiro Setor na Cultura"): [
        "9c08dbcf-2452-4427-a77a-e54b5f7c38b9",
        "fac56876-3eda-4b70-96b2-292a3780bc5a",
    ],
    (
        "cultura",
        "politica_industrial_audiovisual",
        "Política Industrial para o Setor Audiovisual",
    ): ["42b0db54-3b20-47f7-84b9-aae5e8c36c30", "baccc6ea-fa8e-4c94-b25c-c23f13698fe7"],
    (
        "cultura",
        "preservacao_difusao_patrimonio",
        "Preservação e Difusão de Patrimônios Culturais",
    ): [
        "152e99c3-86d8-4413-8d09-7944469e8aa7",
        "669b26a4-ab09-44b0-9449-2916c7e1a600",
        "e01ab57c-9e4b-46fc-b721-81c05e978533",
    ],
    ("cultura", "reforma_lei_rouanet", "Reforma da Lei Rouanet e Fusão MEC-Cultura"): [
        "4b014955-319c-4c31-82a1-055decb2dcb4"
    ],
    ("cultura", "regulamentacao_streaming_vod", "Regulamentação do Streaming (VOD)"): [
        "0a960436-1344-4d83-980c-89e96e0b4c17"
    ],
    (
        "tecnologia",
        "apoio_mulheres_ciencia_pesquisa",
        "Apoio à Participação de Mulheres na Ciência e Pesquisa",
    ): ["8678e23d-7c08-465e-825f-cc584ae1e20f"],
    (
        "tecnologia",
        "apoio_tecnico_credito_desburocratizacao_inovacao",
        "Apoio Técnico, Crédito, Desburocratização e Incentivo à Inovação",
    ): ["748ef70b-f73c-4f6f-a11d-74ac14f1db66"],
    ("tecnologia", "atrair_infraestrutura_digital", "Atração de Infraestrutura Digital"): [
        "3775a4da-3f27-40d8-bfaf-19d5a396777a"
    ],
    ("tecnologia", "combate_crimes_digitais", "Combate a Crimes Digitais"): [
        "0a101169-cf50-4c20-80d8-d49c9d18d5b2",
        "2f639677-4b8d-4ded-a576-10b86e046da1",
        "3fad7e99-31d0-495c-9cc6-b43db30f0924",
    ],
    (
        "tecnologia",
        "consolidar_sistema_protecao_trabalhadores_economia_digital",
        "Consolidação de Sistema de Proteção para Trabalhadores da Economia Digital",
    ): ["38c833bc-3225-4e82-8f00-2a760e8d052b"],
    ("tecnologia", "data_centers_sustentaveis", "Data Centers Sustentáveis"): [
        "3d3a084a-6e3a-4acc-ab55-3dc6805a8d88",
        "629e754a-099d-4ec1-b22b-1d47d4504990",
        "88e045be-a6cc-49f3-9c1b-5f6ffd975b78",
        "8c85784d-8efd-4b90-ad67-86479079c6a0",
        "ac589724-0453-4199-8a41-906961c796a9",
    ],
    (
        "tecnologia",
        "desenvolvimento_tecnologias_proprias",
        "Desenvolvimento de Tecnologias Nacionais",
    ): [
        "007ad4aa-d765-471e-b37e-bf6eec42b19c",
        "033b336d-e40a-4e83-897e-ed5de2be0cdd",
        "27e71001-4b8b-4e71-9741-9b46b299047f",
        "450b5bf1-a1f5-494c-9b44-ee2b66fadff4",
        "714fdc79-416e-4643-a7f4-c12b6e1a485c",
        "9177f412-973c-49ec-85c7-f64b9454b251",
        "9d8ec2d3-6713-4a31-bf82-f26c0d8ae366",
        "b40ffec1-d902-4cab-8b33-039eef2cef9c",
    ],
    ("tecnologia", "digitalizacao_governo_digital", "Digitalização e Governo Digital"): [
        "023b1f5d-7f94-409f-a69f-5e24c9708933",
        "14918760-962f-49f7-bbe1-1e134a154409",
        "510ef872-4635-48b0-8a50-301ff38199b2",
        "51924c3c-c7ab-405e-91ec-99998fd9b6b8",
        "5f93107f-a308-4ff5-b0d8-96c0bb6b4411",
        "638a97b6-9e54-43a2-be00-cc237814efa2",
        "65a8d486-f6b3-417d-b560-0f5082ada0c9",
        "685aad46-48df-4a70-90e5-a0e32d60400b",
        "68ab566e-6120-44ef-9ff4-f9a74526e397",
        "7089d0f6-31e4-47a6-b981-3a1ac8f5c4a5",
        "728ddcad-9c74-4e23-93d1-6129c6635915",
        "7dc77849-8366-4484-84c8-674967139722",
        "7e14cee5-ed49-4442-966b-c0299ce194fc",
        "895a0884-efed-4733-975b-e7f7ed5ff229",
        "8d4cc7e1-c35d-4849-92bd-eb4f6b578cf2",
        "97604955-7700-420b-866e-e1eb61755e72",
        "9c4947dd-f513-4170-be8b-010a17274258",
        "9ce85b79-93d2-47b9-9f8b-27e8cab5a2d5",
        "aa1eb307-ba41-4a9a-a346-81c3ae63db31",
        "ac7b15ef-a284-4d90-b459-b165dfe7aae9",
        "b298f9cb-ccad-4e8b-919a-8b23be2481c8",
        "dd11b6ae-190a-4018-bfc2-33bbc524f5af",
        "e3a6b7fb-bd0e-437d-a43c-bd6ea3c2524e",
    ],
    ("tecnologia", "educacao_tecnologia", "Educação e Tecnologia"): [
        "038e6f60-c176-4d62-aa50-40e06f154ce0",
        "0eddbf9b-a717-41bd-96d6-968aef4f1b10",
        "5d993170-116e-4f7c-8704-784d738ee1d5",
        "df45df61-2137-4e97-8134-03c356ae157e",
        "e22c553c-f750-4ef1-9562-387f8c4a67b8",
        "e4d57406-b4ec-4772-85fc-1cb7510c71cf",
    ],
    ("tecnologia", "financiamento_ciencia_tecnologia", "Financiamento para Ciência e Tecnologia"): [
        "44852d02-ab3f-4ac4-9c0d-4e75fc7f6dbe",
        "6f665bed-b4e2-4ce9-8cbd-eab88a6b64a3",
        "be663632-e551-402f-aef2-f834ad497e41",
        "c67df809-c1ce-489e-8876-0c91d3ad2f2c",
        "d00264dc-47e1-48b5-a7ad-620656a68c2e",
        "f1ea5bf5-e0f9-45a4-9414-36c7d3aac48a",
    ],
    (
        "tecnologia",
        "fortalecer_concorrencia_mercados_digitais",
        "Fortalecimento da Concorrência em Mercados Digitais",
    ): ["3a02c345-071d-4979-83b9-3b460de02421"],
    (
        "tecnologia",
        "gestao_democratica_infraestrutura_digital",
        "Gestão democrática da infraestrutura digital por conselhos",
    ): ["84022e96-6354-4383-92a9-d87d7cfd4fbc"],
    (
        "tecnologia",
        "governanca_tecnologias_digitais_ia",
        "Governança de Tecnologias Digitais e IA",
    ): ["b9aafe77-46e7-495f-95c7-ed23a11d4d6c"],
    ("tecnologia", "incentivo_startups_tecnologia", "Incentivo a Startups de Tecnologia"): [
        "20168fb0-259b-413c-88bd-4cb16e1ad6f8",
        "4ed931f7-5736-46f2-b2b3-51d807f9145f",
        "4fa48406-82ea-40bc-a36d-97a9b23dfe65",
        "597a6d70-0e57-44f8-a3c4-059eb948d80c",
        "b8fa7f06-6959-4992-a6ee-ddbf8cb9d65e",
        "e2cfc267-3ed5-4156-a252-709a835f94f6",
    ],
    ("tecnologia", "infraestrutura_conectividade", "Infraestrutura e Conectividade Digital"): [
        "04b24a94-5028-4c95-ae0a-493376af555c",
        "08dcd6af-fd2e-475a-91f3-43d2df6ee1b8",
        "126a48b5-03e5-4c04-8532-c10d5be7879e",
        "15bb1ba8-674a-488c-97c7-13a96e3d1ba0",
        "169a4af5-6b21-4041-af8d-c414b28da1b4",
        "1b5df8bc-f5bf-4e93-b00a-a2f829556aef",
        "2daca963-5846-445a-9c2c-25721bc1bac3",
        "498a9aa4-a9c0-4fe2-9094-398d36fc1198",
        "51c595c7-2d73-40d5-91c5-64639444b7d9",
        "5abca9a9-0d35-434b-9fd0-af0ab058a214",
        "5c9889f4-d5c7-4405-9a8d-cca6ef90e234",
        "7d6fec4c-9693-4b33-a706-e1ec98ae58c2",
        "7fe1df92-e6f2-4352-9497-0b190aae3dd0",
        "acbf1b15-f437-45e2-ad53-4352ea3a45c3",
        "c280ed6a-ba9a-4a48-9414-596ff9250b0f",
        "c490dc8a-56bb-4c38-adc4-ef6bf9819f43",
        "d11c39fd-8c84-4db8-b95d-ecf893f46d41",
        "febf3cba-e21a-41c5-ad61-fd62f1c3b021",
    ],
    ("tecnologia", "inovacao_pesquisa_desenvolvimento", "Inovação, Pesquisa e Desenvolvimento"): [
        "02c7947d-24fc-4982-86e5-ebd47656634d",
        "13fc82d3-c41e-44b0-9a75-e2222a6391bb",
        "1aca9cc6-5b47-40db-b9bb-0b270a4062cf",
        "2d66616b-61bf-428f-ab37-ff1c9870d370",
        "4070d972-ef47-4b94-8d2c-f6d6f586e9af",
        "42360bbf-43b9-47cf-9a38-5a5d65560440",
        "44610473-51ff-4198-b766-ac67e8edde4f",
        "49f56ce3-0d65-4e06-8013-203b0fbc56a0",
        "5532d00d-408f-4e8f-a32a-604bbb542e05",
        "55409b6c-9e6c-4188-a7cc-5dc74de28f89",
        "5671df56-4784-473d-81c5-48a2d5b805e3",
        "59523ef6-1f30-4de6-a240-e5ec47bf13dd",
        "5f2c35f3-0390-4209-bf2c-87e0aaf4c81f",
        "61c693a0-c38b-43ed-9d86-f50461a2803f",
        "67dd1999-3dec-4338-84c9-5b50c00e2aef",
        "6e18dbf8-f71b-44d7-ac2d-5d79ce188e34",
        "81ae11a8-fdfe-42e2-ae93-d9df4a3fd8a2",
        "841ab322-f138-4c83-93d1-8e5a8a22f8d2",
        "8d648d34-2b8c-4111-9c4b-c86de9e87248",
        "9672e91d-6f0c-4504-a119-7af0b11e7b6e",
        "97af6905-6db2-4f91-8abb-9a7ee0f6aefb",
        "98a195e9-5a03-43cf-bb16-254653d1cb70",
        "9b54d467-9096-4f30-aa9b-df3e9ec8bfdf",
        "a0a43a56-9d90-479e-a20b-12c239d9b504",
        "a6ca3c3b-a8a4-4048-a32d-ea051a653cd3",
        "acbc73dc-62d1-4fdf-ad96-c38bf7f96a6c",
        "b206d717-29ea-48fd-a031-5200cc5aa5f9",
        "b65f5d61-9489-4716-9d3b-a1fa7923a73f",
        "c6ca91e2-295e-43bd-b719-9ea22b0411c1",
        "cdbf3586-0fbd-4161-ac2c-49bfa0ab2bf7",
        "e43a68b5-e3d1-40be-83dd-c724c382b5f7",
        "f87c967b-c4b9-4876-a2d2-1220670d4ca8",
        "f9b8b187-894f-4fe8-9dd8-d58845dbb3f1",
    ],
    ("tecnologia", "inteligencia_artificial_ia", "Inteligência Artificial (IA)"): [
        "073d7840-87ca-4117-8de2-e4464edae154",
        "0fb56785-12f8-4620-ad20-b03a424ac5e6",
        "1f551b10-82d4-4809-aff8-8211a7f04d2e",
        "229ff890-b095-40e1-b167-4c010744291b",
        "330e3449-a53d-4b42-946e-08166874c2aa",
        "3b242781-96cd-418f-9f52-87f2787b5fc1",
        "409ded4c-1f0a-4fb7-84ea-175d7c5768c1",
        "6510e1c4-0bb3-4c84-9bd3-99c8f71018bb",
        "8bd8f10a-040a-4c65-899d-f44296c51420",
        "a675dc76-c813-45f3-ba2e-422338ad4fe7",
        "b4df20a5-13b0-487c-bf31-0d2c0a4efd29",
        "dcc6f32e-8d40-48b2-a8b6-8064cca05457",
    ],
    ("tecnologia", "letramento_cidadania_digital", "Letramento e Cidadania Digital"): [
        "3476b817-a51e-499e-a04c-014390d59dde",
        "3836b575-bfb2-4808-88d6-46a535f5f948",
        "e941bff1-c9b4-49c4-a8c8-d95fd2655210",
        "fae1dc84-bc63-41ff-a907-39f3d92edbb8",
        "fc740904-9538-470b-9679-daadccb1c340",
    ],
    ("tecnologia", "prontuario_eletronico_unico", "Prontuário Eletrônico Único e Saúde Digital"): [
        "b9d8ae24-d57e-467d-afa2-6a4a0e0b4b55"
    ],
    ("tecnologia", "protecao_dados_pessoais", "Proteção de Dados Pessoais"): [
        "46145018-e04c-4525-8e25-c78a51f83bfc",
        "b268f9ff-722e-4017-919b-9da05340d621",
        "ba569e16-9963-46fe-b39f-00f1a8975254",
    ],
    ("tecnologia", "saude_digital_telemedicina", "Transformar Saúde Brasileira em Saúde Digital"): [
        "068848a8-6ad9-44bb-b58a-0d05e46b8169",
        "079bce58-446a-4caf-b01c-da7789f6d88f",
        "0b7f39e1-6330-406a-be91-2d614d507af0",
        "0f7f823b-8d61-4788-b916-e6329d43bef5",
        "22ca8edf-b9a1-4145-854a-0bd3d3a06d7b",
        "2dcde48f-dc2f-4529-8d5f-4ff59b9ef2ee",
        "44e1e7c1-5e55-48d9-bdbd-6e38f36b2ecb",
        "4f40a2c2-7181-469f-bcd4-35ab43c8b580",
        "525d691b-2ecd-4121-81eb-6b78d5a2d8fc",
        "7609a1d0-c035-4031-a5ed-3a42ffe965bf",
        "9020a146-00be-4b0d-93f8-e8b8d7ed7ecd",
        "9ca46813-0aed-400e-8450-94a19c69a8c7",
        "a0c02a08-55a4-4eac-ac80-d6759ec68c57",
        "a7807d4c-1f5d-4305-adcb-388ace3971c2",
        "bcdc0751-630e-4f56-b420-7dc55a99b44b",
        "c5b48bf9-b5c8-40cb-8c38-f6033235e469",
        "d13b35ae-88db-415a-b0a1-455ef3ac021f",
        "d2ab82a7-c3a6-4aa4-a1b6-63d654909478",
        "e68eaeba-3695-465f-8974-0c71f9bab23f",
        "f2ea4583-06fb-4713-b3c9-c185bc2efa06",
    ],
    ("tecnologia", "soberania_ciberseguranca", "Soberania e Cibersegurança Digital"): [
        "229d2d8c-4ada-4ca4-8506-378a3583efda",
        "34bb172e-6e67-460d-a5b3-7f0cc92efabc",
        "8bcc8a40-a20d-4dda-910a-54c5860e865d",
        "8e999845-bd53-4e24-a5f2-839e8750be22",
        "df199dae-943a-4c67-8dd9-eef8b172a2de",
        "e8c00c74-abb0-41e6-a0a8-4ec88fb84e26",
    ],
    ("tecnologia", "sus_fila_zero", "SUS Fila Zero e Tecnologia na Saúde"): [
        "fd386a51-b075-493f-8751-c375f47a37ca"
    ],
    ("tecnologia", "tecnologia_agronegocio", "Tecnologia no Agronegócio"): [
        "27cc396c-91e3-4b92-8bab-c4358d8055b4",
        "292eb7dd-154f-4cf2-8994-4aa6252988cb",
        "3c6c5feb-cc81-4fd5-9662-c83be9744cb1",
        "66b2a475-34f2-4e3b-af9c-a5432daa5549",
        "87ec0283-d192-4361-a502-542c55e207ff",
        "d3aa57b3-a079-474f-9405-152c3bcff379",
        "e8ea9337-fbde-414a-8482-3dca173cf5f1",
        "f143cb37-06ee-412a-8cd4-58735957f132",
    ],
    ("tecnologia", "tecnologia_assistiva", "Tecnologia Assistiva"): [
        "887f7060-acf3-4162-8e2e-4b08e51bc23c"
    ],
    ("tecnologia", "tecnologia_defesa_nacional", "Tecnologia para Defesa Nacional"): [
        "0b00a9a1-d62a-460b-96bd-46eb08fc4395",
        "19302c42-ba2f-48a5-b741-0e55e32b0cf5",
        "7114976f-c522-4084-92ec-b13e4488c977",
        "a2dd8844-0578-4d69-8541-fb98aad3bcbd",
    ],
    ("tecnologia", "tecnologia_meio_ambiente", "Tecnologia e Monitoramento Ambiental"): [
        "1a91f729-b8c9-40f3-9317-fb7961398db6",
        "781e74d8-e344-40a2-91ec-d148435957e2",
        "c5480262-8fbe-4214-b157-9d166e6930d2",
    ],
    ("tecnologia", "tecnologia_seguranca_publica", "Tecnologia na Segurança Pública"): [
        "4f9f968c-236a-4563-a5b7-5b7adc613e70",
        "6972e8ca-f667-4bd7-a4b3-dce9790cbd52",
        "6ec8e836-c3e0-47b4-acf6-2a3c8e6bc977",
        "89caf8ac-eb8c-4e57-9730-72a56165ecea",
        "b44d5560-176d-4616-adf2-6e23ed5d00e4",
        "beab47f6-6a35-4f70-a1c1-d0cad2f330b9",
        "fa14b140-3cc3-4ac5-95c6-a82edf2cb51b",
    ],
    (
        "tecnologia",
        "trabalho_plataformas_digitais",
        "Condições de Trabalho em Plataformas Digitais",
    ): [
        "044d2fc0-6cf1-4319-b524-586df14f5668",
        "53d9b93d-14a5-40a7-a6fc-c90f26791e87",
        "56958991-cc9c-4b52-9766-4dd2fa7648e5",
        "8beb7d69-2f19-4b26-9372-c3aa2e911b51",
    ],
    (
        "tecnologia",
        "transformacao_digital_mpe",
        "Transformação Digital para Micro e Pequenas Empresas",
    ): [
        "0f90e7c7-2cd6-4819-87bc-f7eae7ec93e7",
        "58ef010d-c58d-43ce-bc2e-79201c5b0c07",
        "6e8d9fd3-7adc-429d-b16c-e11c38a8deb9",
        "b95e613f-b6da-4c9f-a6a9-f16c84acc0c1",
    ],
    ("tecnologia", "transparencia_plataformas_digitais", "Transparência de Plataformas Digitais"): [
        "7dee46b8-c9c6-462e-ad62-8843caed7e50",
        "96073ada-c1dc-4d78-85b7-d16125036278",
        "9924f20d-4658-46cf-bbd1-6ed2f12bc50a",
        "a21ac17d-d932-47d6-bc69-e3459c0fe60d",
        "a9dbea93-fd48-4804-8b06-2d70f2f84d23",
        "b61fdbec-bcc9-487b-bd3f-a30c6f5e8bf5",
        "f3bde770-0412-49eb-b8ed-5b5c2045c673",
    ],
    ("tecnologia", "uso_softwares_livres", "Uso de Softwares Livres e Bens Públicos Digitais"): [
        "e1050149-b0f9-4240-80fc-c07bef6f9718"
    ],
}


def _topic_id(area: str, slug: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"na-real:topic:{area}:{slug}"))


def _audit_id(commitment_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"na-real:audit:0003:{commitment_id}"))


def upgrade() -> None:
    bind = op.get_bind()
    ids_by_axis = {
        axis: [
            commitment_id
            for (area, _, _), ids in TARGETS.items()
            if area == axis
            for commitment_id in ids
        ]
        for axis in EXPECTED_COUNTS
    }
    actual_counts = {axis: len(ids) for axis, ids in ids_by_axis.items()}
    if actual_counts != EXPECTED_COUNTS:
        raise RuntimeError(f"Invalid embedded axis mapping counts: {actual_counts}")

    all_ids = [commitment_id for ids in ids_by_axis.values() for commitment_id in ids]
    existing = {
        row.id: row.topic_id
        for row in bind.execute(
            sa.text("SELECT id, topic_id FROM commitments WHERE id IN :ids").bindparams(
                sa.bindparam("ids", expanding=True)
            ),
            {"ids": all_ids},
        )
    }
    missing = sorted(set(all_ids) - set(existing))
    if missing:
        raise RuntimeError(f"Axis migration source commitments are missing: {missing[:5]}")

    now = datetime.now(UTC)
    for (area, slug, label), commitment_ids in TARGETS.items():
        target_id = bind.scalar(
            sa.text("SELECT id FROM topics WHERE area = :area AND slug = :slug"),
            {"area": area, "slug": slug},
        )
        if target_id is None:
            target_id = _topic_id(area, slug)
            bind.execute(
                sa.text(
                    "INSERT INTO topics (id, area, slug, label, description, sort_order) "
                    "VALUES (:id, :area, :slug, :label, NULL, 100)"
                ),
                {"id": target_id, "area": area, "slug": slug, "label": label},
            )
        for commitment_id in commitment_ids:
            before_id = existing[commitment_id]
            bind.execute(
                sa.text("UPDATE commitments SET topic_id = :topic_id WHERE id = :id"),
                {"topic_id": target_id, "id": commitment_id},
            )
            bind.execute(
                sa.text(
                    "INSERT INTO audit_events "
                    "(id, actor, action, entity_type, entity_id, "
                    "before_json, after_json, created_at) "
                    "VALUES (:id, :actor, :action, 'commitment', :entity_id, "
                    ":before_json, :after_json, :created_at)"
                ),
                {
                    "id": _audit_id(commitment_id),
                    "actor": MIGRATION_ACTOR,
                    "action": MIGRATION_ACTION,
                    "entity_id": commitment_id,
                    "before_json": json.dumps({"topic_id": before_id}),
                    "after_json": json.dumps(
                        {"topic_id": target_id, "area": area, "slug": slug}, ensure_ascii=False
                    ),
                    "created_at": now,
                },
            )


def downgrade() -> None:
    bind = op.get_bind()
    events = list(
        bind.execute(
            sa.text(
                "SELECT id, entity_id, before_json FROM audit_events "
                "WHERE actor = :actor AND action = :action"
            ),
            {"actor": MIGRATION_ACTOR, "action": MIGRATION_ACTION},
        )
    )
    for event in events:
        before_id = json.loads(event.before_json)["topic_id"]
        bind.execute(
            sa.text("UPDATE commitments SET topic_id = :topic_id WHERE id = :id"),
            {"topic_id": before_id, "id": event.entity_id},
        )
    bind.execute(
        sa.text("DELETE FROM audit_events WHERE actor = :actor AND action = :action"),
        {"actor": MIGRATION_ACTOR, "action": MIGRATION_ACTION},
    )
    for area, slug, _ in TARGETS:
        target_id = _topic_id(area, slug)
        bind.execute(
            sa.text(
                "DELETE FROM topics WHERE id = :id "
                "AND NOT EXISTS (SELECT 1 FROM commitments WHERE topic_id = :id)"
            ),
            {"id": target_id},
        )
