import Link from "next/link";
import HomeApplySteps from "@/components/HomeApplySteps";
import SchoolDirectory from "@/components/SchoolDirectory";
import { SCHOOLS } from "@/lib/schools";

function ArrowIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" fill="none">
      <path d="M4.25 10h11.5m-4.5-4.5 4.5 4.5-4.5 4.5" />
    </svg>
  );
}

// Questions réelles, dans les langues que l'assistant comprend. Ce sont des exemples :
// les remplacer librement quand le catalogue change (mêmes exemples dans ChatBox.tsx).
const EXAMPLES = [
  { language: "Français", question: "Quelles sont les conditions d'admission en génie civil à l'IIT ?" },
  { language: "Arabizi", question: "9adech el frais mta3 el genie informatique fel IIT ?" },
  { language: "English", question: "What languages do I need for the ISB MBA?" },
];

export default function Home() {
  return (
    <div className="home">
      <section className="home-hero" aria-labelledby="home-title">
        <div className="home-copy">
          <h1 id="home-title">Trouvez la formation qui vous <span className="home-title-mark">correspond</span>.</h1>
          <p className="home-intro">
            Consultez les formations de l&apos;IIT et de l&apos;ISB, leurs conditions d&apos;admission et leurs
            frais, ou posez vos questions à l&apos;assistant d&apos;orientation. Il comprend le français,
            l&apos;anglais, le tunisien et l&apos;arabizi, et cite les documents sur lesquels il s&apos;appuie.
          </p>
          <div className="hero-actions">
            <Link href="/programs" className="btn btn-gold">
              Explorer les formations <ArrowIcon />
            </Link>
            <Link href="/chat" className="btn btn-on-navy">
              Poser une question
            </Link>
          </div>
          <p className="home-schools-line">
            {SCHOOLS.map((school) => (
              <span key={school.code} className="home-schools-item">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={school.emblem} alt="" height={30} width={Math.round(30 * school.emblemRatio)} />
                {school.name}
              </span>
            ))}
          </p>
        </div>

        <aside className="home-examples" aria-labelledby="home-examples-title">
          <h2 id="home-examples-title">Exemples de questions</h2>
          <ul>
            {EXAMPLES.map((example) => (
              <li key={example.question}>
                <Link href={`/chat?q=${encodeURIComponent(example.question)}`} className="home-example">
                  <span className="home-example-language">{example.language}</span>
                  <span className="home-example-question" dir="auto">{example.question}</span>
                </Link>
              </li>
            ))}
          </ul>
          <p className="home-examples-note">
            La question s&apos;ouvre dans l&apos;assistant ; vous pouvez la modifier avant de l&apos;envoyer.
          </p>
        </aside>
      </section>

      <HomeApplySteps />

      <SchoolDirectory />
    </div>
  );
}
