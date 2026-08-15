import {
  ArrowRight,
  BookOpenText,
  Braces,
  CheckCircle2,
  FileCheck2,
  FileSearch,
  FileText,
  Mail,
  MessageSquareText,
  ScanText,
  ShieldCheck,
  TriangleAlert,
  UserRoundCheck,
} from 'lucide-react'
import { Brand } from './components/Brand'
import { SiteHeader } from './components/SiteHeader'

const stages = [
  { icon: FileSearch, title: 'Fonte oficial', text: 'Candidaturas, fotos e PDFs vêm do Portal de Dados Abertos do TSE.' },
  { icon: ScanText, title: 'Leitura por página', text: 'O texto é preservado com número de página. Se necessário, usamos OCR local.' },
  { icon: Braces, title: 'Extração com IA', text: 'O Gemini lê as páginas e devolve uma lista JSON. Cada ação concreta vira um compromisso separado.' },
  { icon: FileCheck2, title: 'Validação automática', text: 'O código confere página, citação literal, ação, especificidade e base temporal.' },
  { icon: UserRoundCheck, title: 'Triagem editorial', text: 'Os temas são alinhados e cada item fica disponível para aprovação, edição ou rejeição.' },
  { icon: BookOpenText, title: 'Comparação pública', text: 'O resultado aparece em linguagem simples, resumo fiel e trecho original.' },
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

      <section className="attention-note" role="note" aria-label="Atenção sobre a extração">
        <TriangleAlert aria-hidden="true" />
        <div><strong>ATENÇÃO: A extração pode errar</strong><p>Por isso cada explicação aponta para o trecho e a página do documento oficial.</p></div>
      </section>

      <section className="about-maker">
        <div className="maker-mark" aria-hidden="true">PM</div>
        <div><span>Quem fez</span><h2>Pedro Markun</h2><p>Em 2024, foi candidato a vereador em São Paulo numa candidatura híbrida com a Lex, uma inteligência artificial legislativa criada por ele para apoiar participação cidadã, formulação de políticas públicas e fiscalização.</p></div>
        <a href="mailto:pedro@markun.com.br"><Mail aria-hidden="true" />pedro@markun.com.br</a>
      </section>

      <section className="method-cta"><h2>Agora compare por conta própria.</h2><a className="button primary" href="/comparar">Ir para o comparador <ArrowRight /></a><p><ShieldCheck />A fonte oficial está sempre a um clique.</p></section>
      <footer className="method-footer"><Brand /><span>Planos oficiais em português claro.</span><a href="mailto:pedro@markun.com.br">Contato</a></footer>
    </main>
  </div>
}
