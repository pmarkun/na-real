import {
  ArrowRight,
  BookOpenText,
  Braces,
  Check,
  CheckCircle2,
  FileCheck2,
  FileSearch,
  FileText,
  Mail,
  MessageSquareText,
  ScanText,
  ShieldCheck,
  Sparkles,
  UserRoundCheck,
  X,
} from 'lucide-react'
import { Brand } from './components/Brand'
import { SiteHeader } from './components/SiteHeader'

const stages = [
  { icon: FileSearch, title: 'Fonte oficial', text: 'Candidaturas, fotos e PDFs vêm do Portal de Dados Abertos do TSE.' },
  { icon: ScanText, title: 'Leitura por página', text: 'O texto é preservado com número de página. Se necessário, usamos OCR local.' },
  { icon: Braces, title: 'Extração com IA', text: 'A IA devolve uma lista JSON e separa cada ação concreta em um compromisso.' },
  { icon: FileCheck2, title: 'Validação automática', text: 'O código confere página, citação literal, ação, especificidade e base temporal.' },
  { icon: UserRoundCheck, title: 'Triagem editorial', text: 'Os temas são alinhados e cada item fica disponível para aprovação, edição ou rejeição.' },
  { icon: BookOpenText, title: 'Comparação pública', text: 'O resultado aparece em linguagem simples, resumo fiel e trecho original.' },
]

const aiHelps = [
  'Encontrar compromissos concretos no PDF',
  'Separar ações diferentes do mesmo parágrafo',
  'Sugerir área e tema para comparação',
  'Criar uma versão em linguagem simples',
  'Agrupar propostas sobre o mesmo assunto',
]

const aiCannot = [
  'Inventar o que não está no plano',
  'Avaliar se a proposta é boa ou viável',
  'Dar nota ou recomendar candidatura',
  'Tratar silêncio como posição política',
  'Publicar conteúdo por conta própria',
]

const limits = [
  { title: 'O site mostra o que está escrito', text: 'Não completamos lacunas com informação externa.' },
  { title: 'Ausência não é oposição', text: 'Se não há proposta aprovada sobre um tema, isso não prova que a candidatura seja contra.' },
  { title: 'Comparar não é julgar viabilidade', text: 'O Na Real organiza compromissos; não prevê custo, impacto ou chance de execução.' },
  { title: 'A extração pode errar', text: 'Por isso cada explicação aponta para o trecho e a página do documento oficial.' },
]

export default function HowItWorks() {
  return <div className="app-shell method-page">
    <SiteHeader activePage="method" />
    <main>
      <section className="method-hero">
        <div>
          <h1>Do PDF oficial à comparação — sem esconder o caminho.</h1>
          <p>A IA ajuda a encontrar e organizar propostas. Regras verificáveis e transparência editorial decidem o que pode ir ao ar.</p>
        </div>
        <div className="document-flow" aria-hidden="true">
          <FileText className="source-document" />
          <span className="flow-line line-one" />
          <span className="flow-line line-two" />
          <span className="flow-line line-three" />
          <div><MessageSquareText /><i /><i /></div>
          <div><BookOpenText /><i /><i /></div>
          <div><ShieldCheck /><i /><i /></div>
        </div>
      </section>

      <section className="method-section process-section">
        <h2>Como uma proposta chega até você</h2>
        <ol className="process-line">
          {stages.map(({ icon: Icon, title, text }, index) => <li key={title}>
            <span className="stage-number">{String(index + 1).padStart(2, '0')}</span>
            <Icon aria-hidden="true" />
            <h3>{title}</h3>
            <p>{text}</p>
          </li>)}
        </ol>
        <p className="method-disclosure"><ShieldCheck aria-hidden="true" /><span><strong>Sobre esta primeira publicação:</strong> os dez planos foram liberados em lote depois das validações automáticas de estrutura e citação. O painel registra e permite revisão humana item a item, que ainda não foi concluída integralmente.</span></p>
      </section>

      <section className="method-section ai-section">
        <h2>O que a IA faz — e o que ela não faz</h2>
        <div className="ai-columns">
          <div className="ai-list helps"><h3><Sparkles aria-hidden="true" />A IA ajuda a</h3><ul>{aiHelps.map((item) => <li key={item}><Check aria-hidden="true" /><span>{item}</span></li>)}</ul></div>
          <div className="ai-list cannot"><h3><ShieldCheck aria-hidden="true" />A IA não pode</h3><ul>{aiCannot.map((item) => <li key={item}><X aria-hidden="true" /><span>{item}</span></li>)}</ul></div>
        </div>
        <p className="provider-note">Nesta versão, o provedor configurado é o Gemini. O pipeline usa uma interface própria: outro modelo pode ser conectado, mas precisa devolver o mesmo JSON e passar pelas mesmas regras.</p>
      </section>

      <section className="evidence-section">
        <div><h2>Toda proposta precisa deixar rastros</h2><p>A explicação nunca deve ser um beco sem saída.</p></div>
        <ol className="evidence-chain">
          <li><MessageSquareText aria-hidden="true" /><strong>Explicação simples</strong><span>O que a ação quer dizer.</span></li>
          <ArrowRight aria-hidden="true" />
          <li><BookOpenText aria-hidden="true" /><strong>Trecho literal</strong><span>Citação exata do plano.</span></li>
          <ArrowRight aria-hidden="true" />
          <li><FileText aria-hidden="true" /><strong>Página do PDF</strong><span>Documento oficial do TSE.</span></li>
        </ol>
        <ul className="evidence-records"><li><CheckCircle2 />Hash do documento</li><li><CheckCircle2 />Versão do prompt</li><li><CheckCircle2 />Registro de revisão</li></ul>
      </section>

      <section className="method-section limits-section">
        <div className="limits-copy"><h2>Limites que a gente assume</h2><ol>{limits.map((item, index) => <li key={item.title}><span>{String(index + 1).padStart(2, '0')}</span><div><h3>{item.title}</h3><p>{item.text}</p></div></li>)}</ol></div>
        <aside aria-label="Compromisso de transparência"><BookOpenText /><blockquote>Se algo parecer estranho, confira a fonte. Ela vale mais do que a nossa explicação.</blockquote><span><CheckCircle2 />Trecho e página do plano oficial.</span></aside>
      </section>

      <section className="about-maker">
        <div className="maker-mark" aria-hidden="true">PM</div>
        <div><span>Quem fez</span><h2>Pedro Markun</h2><p>Hacker e ativista de tecnologia cívica, cofundador da Transparência Hacker e do Ônibus Hacker. Trabalha há anos na interseção entre tecnologia, política e participação cidadã.</p></div>
        <a href="mailto:pedro@markun.com.br"><Mail aria-hidden="true" />pedro@markun.com.br</a>
      </section>

      <section className="method-cta"><h2>Agora compare por conta própria.</h2><a className="button primary" href="/comparar">Ir para o comparador <ArrowRight /></a><p><ShieldCheck />A fonte oficial está sempre a um clique.</p></section>
      <footer className="method-footer"><Brand /><span>Planos oficiais em português claro.</span><a href="mailto:pedro@markun.com.br">Contato</a></footer>
    </main>
  </div>
}
