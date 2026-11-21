// Dev-only gallery of the design system (route /design when demo tools are on). Copy comes from the HTML
// references in docs/Design; it is a preview, not a screen.

import {
  BadgeIndianRupee,
  Bell,
  CreditCard,
  FolderClock,
  Globe,
  HandCoins,
  HeartPulse,
  House,
  KeyRound,
  Landmark,
  LifeBuoy,
  Lock,
  Scale,
  Settings,
  ShieldCheck,
  TrendingUp,
  TriangleAlert,
  Users,
} from 'lucide-react';
import { useCallback, useState, type ReactNode } from 'react';

import { useI18n } from '../i18n/I18nProvider';
import {
  ActingForSwitch,
  AlertRow,
  ChapterCard,
  Chapters,
  ChatMessage,
  ChipMenu,
  ClauseExcerpt,
  CommandPalette,
  ConsentRow,
  DsButton,
  FamilyMemberCard,
  FAQ,
  HeroDemoPhone,
  ic,
  LanguageToggle,
  Ledger,
  ListeningOrb,
  MoneyBackItem,
  OptionCard,
  OtpInput,
  Panel,
  PhoneField,
  ProfileMenu,
  ProgressDashes,
  ProofLedger,
  ReadinessRing,
  ScrollStory,
  SetupChecklist,
  Sidebar,
  SiteHeader,
  SosControl,
  SourceNote,
  SourceNotes,
  StatusPill,
  StepMini,
  TabBar,
  Timeline,
  TimelineStep,
  TopBar,
  TrustStrip,
  useCommandShortcut,
} from './index';

const SWATCHES: Array<[string, string]> = [
  ['night', '#06132E'],
  ['night-2', '#0E2552'],
  ['ink', '#0A1F44'],
  ['cyan', '#00B8F0'],
  ['cyan-ink', '#0070C0'],
  ['cyan-wash', '#E5F6FD'],
  ['paper', '#F5F7FA'],
  ['surface', '#FFFFFF'],
  ['mist', '#E3E9F1'],
  ['slate', '#5B6B82'],
  ['slate-2', '#8A97AB'],
  ['amber', '#F59E0B'],
  ['amber-ink', '#8A5300'],
  ['amber-wash', '#FEF4E2'],
  ['green', '#12A150'],
  ['green-ink', '#0B6E37'],
  ['green-wash', '#E4F5EA'],
  ['red', '#E5484D'],
  ['red-ink', '#B4232A'],
  ['red-wash', '#FDECEC'],
];

const HERO = {
  who: ['Me', 'Baba'] as [string, string],
  phrase: 'Aai ki surgery hai. ₹1.6 lakh ka estimate diya hai. Kya karun?',
  checks: ['Read the hospital estimate', "Checked Baba's cover and limits", 'Checked what you can pay safely'],
  title: "Here's the plan for Aai's surgery",
  lines: [
    { label: 'Surgery estimate', value: '₹1,60,000', source: 1 },
    { label: 'Cashless approved', value: '− ₹1,10,000', source: 2, covered: true },
    { label: 'You can pay now', value: '− ₹20,000', source: 3 },
  ],
  total: { label: 'Real gap', from: 160000, to: 30000 },
  recommendation: { title: 'Claim + ₹30,000 plan', body: 'Pay back over 3 months, within your budget.' },
  approveLabel: 'Approve plan',
};

function Section({ title, children, dark }: { title: string; children: ReactNode; dark?: boolean }) {
  return (
    <section className={dark ? 'bg-night py-10 text-on-night' : 'py-10'}>
      <div className="mx-auto max-w-6xl px-6">
        <h2 className="mb-6 font-display text-[30px] font-[650] wdth-88">{title}</h2>
        {children}
      </div>
    </section>
  );
}

function Screen({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="h-full bg-paper px-[18px] pt-[54px]">
      <h5 className="mt-2 mb-1.5 font-display text-[25px] leading-[1.05] font-[650] wdth-86">{title}</h5>
      {children}
    </div>
  );
}

export function DesignGallery() {
  const { locale, setLocale } = useI18n();
  const [who, setWho] = useState('baba');
  const [otp, setOtp] = useState('481');
  const [phone, setPhone] = useState('9822041763');
  const [consent, setConsent] = useState({ savings: true, policy: true, card: false });
  const [palette, setPalette] = useState(false);
  const [acting, setActing] = useState('you');
  const [option, setOption] = useState('plan');
  const openPalette = useCallback(() => setPalette(true), []);
  useCommandShortcut(openPalette);

  return (
    <div className="min-h-screen bg-paper pt-[72px] text-ink">
      <SiteHeader
        overHero={false}
        links={[
          { href: '#how', label: 'How it works' },
          { href: '#family', label: 'Families' },
          { href: '#security', label: 'Security' },
          { href: '#business', label: 'For business' },
          { href: '#faq', label: 'FAQ' },
        ]}
        ctaHref="#get"
      />

      <Section title="Colour (§2)">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {SWATCHES.map(([name, hex]) => (
            <div key={name} className="flex h-[74px] flex-col justify-end rounded-[14px] p-2.5 text-[11.5px] font-semibold ring-1 ring-mist" style={{ background: hex, color: ['night', 'night-2', 'ink', 'cyan-ink', 'slate', 'green', 'green-ink', 'red', 'red-ink', 'amber-ink'].includes(name) ? '#fff' : '#0A1F44' }}>
              {name}
              <span className="font-medium opacity-80">{hex}</span>
            </div>
          ))}
        </div>
      </Section>

      <Section title="Type (§3)">
        <p className="font-display text-hero font-bold">Life happened?</p>
        <p className="mt-4 font-display text-section font-bold">Every rupee shows where it came from.</p>
        <p className="mt-4 font-display text-step font-bold">Prepare</p>
        <p className="mt-4 max-w-[58ch] text-intro text-slate">
          Intro paragraphs are 19px with a 1.55 line height. UI and body text is Inter with tabular figures for amounts:
          <span className="tabular font-semibold text-ink"> ₹1,60,000 · ₹30,000</span>.
        </p>
        <p className="mt-4 font-display text-[40px] font-bold" lang="hi">
          मुश्किल दिनों में मदद
        </p>
      </Section>

      <Section title="Buttons and pills">
        <div className="flex flex-wrap gap-3">
          <DsButton>Send code</DsButton>
          <DsButton variant="cyan">Get the app</DsButton>
          <DsButton variant="ghost">See how it works</DsButton>
          <DsButton variant="sos">Start Money SOS</DsButton>
          <DsButton variant="danger">Stop sharing everything</DsButton>
          <DsButton size="sm">Link accounts</DsButton>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <StatusPill tone="amber">In progress</StatusPill>
          <StatusPill tone="green">Active</StatusPill>
          <StatusPill tone="cyan">1 of 3 done</StatusPill>
          <StatusPill tone="slate">Pending</StatusPill>
          <StatusPill tone="red">Fraud</StatusPill>
          <StatusPill tone="night">Acting for Baba</StatusPill>
        </div>
      </Section>

      <Section title="SOS (night)" dark>
        <div className="grid gap-8 md:grid-cols-2">
          <div className="space-y-6">
            <SosControl
              title="Money SOS"
              body="Hold and tell Saathi what happened. Marathi, Hindi or English."
              label="Start Money SOS"
              onPress={() => undefined}
            />
            <ActingForSwitch
              label="Acting for"
              value={who}
              onChange={setWho}
              options={[
                { id: 'me', label: 'Me' },
                { id: 'baba', label: 'Baba', avatar: 'baba' },
              ]}
            />
            <div className="flex gap-6">
              <ProgressDashes total={4} current={2} tone="night" />
            </div>
          </div>
          <ListeningOrb listening />
        </div>
      </Section>

      <Section title="Plan: ledger, sources, options">
        <div className="grid gap-6 md:grid-cols-2">
          <Panel>
            <Ledger
              reveal
              totalAmount="30000.00"
              lines={[
                { label: 'Surgery estimate', value: '₹1,60,000', source: 1 },
                { label: 'Cashless approved', value: '− ₹1,10,000', source: 2, tone: 'covered' },
                { label: 'You can pay now', value: '− ₹20,000', source: 3 },
              ]}
              total={{ label: 'Real gap', value: '₹30,000' }}
            />
            <SourceNotes>
              <SourceNote n={1}>City Hospital estimate</SourceNote>
              <SourceNote n={2}>Baba's policy, clause 4.2</SourceNote>
              <SourceNote n={3}>After EMI and rent</SourceNote>
            </SourceNotes>
            <div className="mt-2.5 grid gap-2.5">
              <OptionCard best title="Claim + ₹30,000 plan" summary="Pay back over 3 months, within your budget." onSelect={() => setOption('plan')} selected={option === 'plan'} />
              <OptionCard title="Full loan of ₹1,60,000" summary="Borrows ₹1.3 lakh more than you need" onSelect={() => setOption('loan')} selected={option === 'loan'} />
            </div>
          </Panel>
          <div className="space-y-4">
            <ClauseExcerpt
              text="Room rent is payable up to 1% of the sum insured per day. Where a higher room category is availed, associated medical expenses shall be payable proportionately…"
              highlight={['1% of the sum insured per day']}
            />
            <ChatMessage from="me">Aai ki surgery hai. ₹1.6 lakh ka estimate diya hai. Kya karun?</ChatMessage>
            <ChatMessage from="saathi">
              I'm on it. I'm using Baba's policy.
              <div className="mt-2.5">
                <StepMini>Read the hospital estimate</StepMini>
                <StepMini>Checked Baba's cover and limits</StepMini>
              </div>
            </ChatMessage>
          </div>
        </div>
      </Section>

      <Section title="Everyday rows and cards">
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-2.5">
            <div className="flex items-center gap-4 rounded-panel border border-mist bg-surface p-4">
              <ReadinessRing score={62} label="62 out of 100" />
              <ReadinessRing score={null} size={110} label="No score yet" />
            </div>
            <AlertRow icon={<TriangleAlert {...ic} />} tone="amber" title="Your EMI on 5 Nov may bounce" detail="₹4,400 short. Fix it in one tap." to="#" />
            <AlertRow icon={<ShieldCheck {...ic} />} tone="cyan" title="Baba's policy caps room rent" detail="₹3,000 a day. Pune rooms cost more." to="#" />
            <div className="rounded-panel border border-mist bg-surface px-4">
              <ConsentRow icon={<Landmark {...ic} />} title="Savings ••4821" detail="EMI and fraud alerts, until 12 Feb" checked={consent.savings} onChange={(on) => setConsent({ ...consent, savings: on })} />
              <ConsentRow icon={<HeartPulse {...ic} />} title="Baba's health policy" detail="Claim help, ends in 61 hours" checked={consent.policy} onChange={(on) => setConsent({ ...consent, policy: on })} />
              <ConsentRow icon={<CreditCard {...ic} />} title="Credit card ••1190" detail="Bill alerts, paused" checked={consent.card} onChange={(on) => setConsent({ ...consent, card: on })} />
            </div>
          </div>
          <div className="space-y-3">
            <Panel title="Aai's surgery" action={<StatusPill tone="amber">In progress</StatusPill>}>
              <Timeline>
                <TimelineStep state="done" title="Cashless request sent" detail="2:14 AM, with estimate and Baba's ID" />
                <TimelineStep state="done" title="Insurer approved ₹1,10,000" detail="2:41 AM" />
                <TimelineStep state="wait" title="Discharge and final bill" detail="Expected Thursday" />
                <TimelineStep state="next" title="Claim settled" detail="We'll check every deduction" />
              </Timeline>
            </Panel>
            <FamilyMemberCard
              name="Baba"
              meta="72, Kothrud"
              status="Active"
              allowed={['See his health policy', 'Raise and track claims for him']}
              never="His money moves only with his OTP"
              footnote="Baba sees everything you do and can remove you any time."
            />
            <MoneyBackItem
              title="Claim deduction"
              detail={'Insurer cut ₹18,000 for "room category"'}
              amount="₹18,000"
              quote="The upgrade was made by the hospital because the eligible room was unavailable…"
              ladder={[{ label: 'Insurer', current: true }, { label: 'Bima Bharosa' }, { label: 'Ombudsman' }]}
              ladderLabel="Where this goes"
              action={<DsButton size="sm" full>Review appeal</DsButton>}
            />
            <MoneyBackItem
              title="Failed UPI to City Hospital"
              detail="Bank must reverse by 9 Nov"
              amount="₹20,000"
              progress={{ value: 0.6, caption: 'Day 3 of 5. After that, the bank owes you ₹100 a day.' }}
            />
          </div>
        </div>
      </Section>

      <Section title="Navigation">
        <div className="grid gap-6 md:grid-cols-[248px_72px_1fr]">
          <div className="h-[560px] overflow-hidden rounded-panel">
            <Sidebar
              label="Main"
              sos={{ to: '/design/sos', label: 'Money SOS' }}
              items={[
                { to: '/design', label: 'Home', icon: House, end: true },
                { to: '/design/alerts', label: 'Alerts', icon: Bell, count: 2 },
                { to: '/design/cases', label: 'Cases', icon: FolderClock },
                { to: '/design/family', label: 'Family', icon: Users },
              ]}
              sections={[
                {
                  id: 'gallery-recover',
                  label: 'Borrow & recover',
                  defaultOpen: true,
                  items: [{ to: '/design/back', label: 'Money back', icon: HandCoins }],
                },
              ]}
              menu={{
                label: 'Rahul Deshmukh, account menu',
                items: [
                  { label: 'Data and consents', icon: KeyRound, onSelect: () => undefined },
                  { label: 'Settings', icon: Settings, onSelect: () => undefined },
                  { label: 'Help', icon: LifeBuoy, onSelect: () => undefined },
                ],
                onLogout: () => undefined,
              }}
              user={{ name: 'Rahul Deshmukh', detail: 'Free plan' }}
            />
          </div>
          <div className="h-[560px] overflow-hidden rounded-panel">
            <Sidebar
              collapsed
              label="Main"
              sos={{ to: '/design/sos', label: 'Money SOS' }}
              items={[
                { to: '/design', label: 'Home', icon: House, end: true },
                { to: '/design/alerts', label: 'Alerts', icon: Bell, count: 2 },
                { to: '/design/family', label: 'Family', icon: Users },
              ]}
              user={{ name: 'Rahul Deshmukh' }}
            />
          </div>
          <div className="space-y-6">
            <div className="overflow-visible rounded-panel border border-mist">
              <TopBar
                crumbs={[{ label: 'Home' }]}
                onSearch={openPalette}
                actingFor={
                  <ChipMenu
                    label={`Acting for: ${acting === 'you' ? 'You' : 'Baba'}`}
                    menuLabel="Acting for"
                    value={acting}
                    onChange={setActing}
                    choices={[
                      { id: 'you', label: 'You' },
                      { id: 'baba', label: 'Baba' },
                    ]}
                  />
                }
                language={
                  <ChipMenu
                    icon={<Globe size={18} strokeWidth={1.8} aria-hidden />}
                    label={{ en: 'English', hi: 'हिंदी', mr: 'मराठी' }[locale]}
                    menuLabel="Language"
                    value={locale}
                    onChange={(id) => setLocale(id as typeof locale)}
                    choices={[
                      { id: 'en', label: 'English' },
                      { id: 'hi', label: 'हिंदी' },
                      { id: 'mr', label: 'मराठी' },
                    ]}
                  />
                }
                unread={2}
                onBell={() => undefined}
                profile={
                  <ProfileMenu
                    user={{ name: 'Rahul Deshmukh', phone: '+91 98220 41763' }}
                    items={[
                      { label: 'Settings', icon: Settings, onSelect: () => undefined },
                      { label: 'Data and consents', icon: KeyRound, onSelect: () => undefined },
                      { label: 'Language', icon: Globe, onSelect: () => undefined },
                      { label: 'Help and support', icon: LifeBuoy, onSelect: () => undefined },
                    ]}
                    onLogout={() => undefined}
                  />
                }
              />
            </div>
            <div className="overflow-hidden rounded-panel border border-mist">
              <TabBar
                label="Main"
                sos={{ to: '/design/sos', label: 'Money SOS' }}
                items={[
                  { to: '/design', label: 'Home', icon: House, end: true },
                  { to: '/design/alerts', label: 'Alerts', icon: Bell, count: 2 },
                  { to: '/design/family', label: 'Family', icon: Users },
                  { to: '/design/back', label: 'Money back', icon: HandCoins },
                ]}
              />
            </div>
            <SetupChecklist
              title="Set up Saathi"
              tasks={[
                { id: 'verify', title: 'Verify your mobile number', body: 'Done just now', done: true },
                { id: 'link', title: 'Link your bank accounts and policies', body: 'Through an RBI-licensed Account Aggregator. Takes about a minute.', done: false, action: <DsButton size="sm">Link accounts</DsButton> },
                { id: 'family', title: 'Add family', body: 'Help your parents in an emergency, with their consent.', done: false, action: <DsButton size="sm" variant="ghost">Add family</DsButton> },
              ]}
            />
          </div>
        </div>
      </Section>

      <Section title="Sign-in inputs">
        <div className="grid max-w-[880px] gap-8 md:grid-cols-2">
          <PhoneField value={phone} onChange={setPhone} />
          <div className="space-y-6">
            <OtpInput value={otp} onChange={setOtp} />
            <OtpInput value="481293" onChange={() => undefined} error="That code didn't match. Check the SMS and try again." />
            <ProgressDashes total={4} current={2} />
          </div>
        </div>
      </Section>

      <section className="bg-night text-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 pt-12 md:grid-cols-[1.08fr_0.92fr]">
          <h2 className="font-display text-hero font-bold">
            <span className="block">Life happened?</span>
            <span className="block">Tell Saathi.</span>
          </h2>
          <HeroDemoPhone script={HERO} />
        </div>
        <div className="mt-16">
          <TrustStrip
            items={[
              { icon: KeyRound, text: 'You approve every share through an RBI-licensed Account Aggregator' },
              { icon: Lock, text: 'No money moves without your approval' },
              { icon: BadgeIndianRupee, text: 'Every number in a plan shows its source' },
              { icon: Scale, text: 'Commission never decides the ranking' },
            ]}
          />
        </div>
      </section>

      <div className="site-theme bg-site-bg text-site-text">
        <Section title="Chapters, story, proof, FAQ (site palette, follows dark mode)">
          <Chapters>
            <ChapterCard index={1} title="Before" body="Warning signs show up weeks early." fact={{ value: '~4%', label: 'of EMIs bounce each month', source: 'Source: example only' }} />
            <ChapterCard index={2} title="During" body="Decisions get made at 2 AM, under pressure." fact={{ value: '~39%', label: 'borrow to pay a hospital bill', source: 'Source: example only' }} />
            <ChapterCard index={3} title="After" body="Money owed is rarely chased." fact={{ value: '71%', label: 'never appeal a claim deduction', source: 'Source: example only' }} />
          </Chapters>
          <ScrollStory
            steps={[
              { kicker: 'Prepare', title: 'Know your gaps before they cost you.', body: 'Saathi reads your cover and savings, with your consent.', bullets: ['Readiness score', 'Cover gaps with sources'], screen: <Screen title="Readiness"><ReadinessRing score={62} label="62" /></Screen> },
              { kicker: 'Detect', title: 'Hear about trouble days ahead.', body: 'EMI, bill and renewal alerts from your own data.', bullets: ['3 days early', 'One-tap fixes'], screen: <Screen title="Your EMI may bounce"><StatusPill tone="amber">3 days ahead</StatusPill></Screen> },
              { kicker: 'Respond', title: 'One clear plan at 2 AM.', body: 'Voice in, plan out, you approve.', bullets: ['Real gap, not the full bill', 'Numbered sources'], screen: <Screen title="The plan"><Ledger lines={[{ label: 'Estimate', value: '₹1,60,000', source: 1 }]} total={{ label: 'Real gap', value: '₹30,000' }} /></Screen> },
              { kicker: 'Recover', title: 'Get back what you are owed.', body: 'Appeals and refunds, tracked.', bullets: ['Cited appeals', 'RBI deadlines'], screen: <Screen title="Money back"><StatusPill tone="cyan">Insurer</StatusPill></Screen> },
            ]}
          />
          <div className="mt-16 grid items-center gap-12 md:grid-cols-[0.9fr_1.1fr]">
            <h3 className="font-display text-section font-bold">Every rupee shows where it came from.</h3>
            <ProofLedger
              markerLabel={(n) => `Source ${n}`}
              lines={[
                { id: 'est', label: 'Surgery estimate', value: '₹1,60,000', source: 's1' },
                { id: 'cov', label: 'Cashless approved', value: '− ₹1,10,000', source: 's2', covered: true },
                { id: 'pay', label: 'You can pay now', value: '− ₹20,000', source: 's3' },
              ]}
              total={{ label: 'Real gap', value: '₹30,000' }}
              sources={[
                { id: 's1', n: 1, title: 'Hospital estimate', body: 'estimate_2nov.pdf, total line' },
                { id: 's2', n: 2, title: "Baba's policy, clause 4.2", body: 'Insurer pre-authorisation' },
                { id: 's3', n: 3, title: 'Your accounts', body: 'After EMI, rent and a safety buffer' },
              ]}
            />
          </div>
          <FAQ
            items={[
              { question: 'Is Saathi a bank or a lender?', answer: 'No. Loans and insurance come from regulated partners.' },
              { question: 'Can my family move my money?', answer: 'No. That can never be granted.' },
            ]}
          />
          <div className="mt-8">
            <LanguageToggle value={locale} onChange={setLocale} />
          </div>
        </Section>
      </div>

      <CommandPalette
        open={palette}
        onClose={() => setPalette(false)}
        items={[
          { id: 'home', group: 'pages', label: 'Home', icon: House, onSelect: () => undefined },
          { id: 'alerts', group: 'pages', label: 'Alerts', icon: Bell, onSelect: () => undefined },
          { id: 'case', group: 'cases', label: "Aai's surgery", hint: 'In progress', icon: FolderClock, onSelect: () => undefined },
          { id: 'sos', group: 'actions', label: 'Start Money SOS', icon: TrendingUp, onSelect: () => undefined },
        ]}
      />
    </div>
  );
}
