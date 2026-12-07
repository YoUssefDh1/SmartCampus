import ChatBox from "@/components/ChatBox";

export default async function ChatPage({ searchParams }: { searchParams: Promise<{ q?: string | string[] }> }) {
  const { q } = await searchParams;
  const draft = typeof q === "string" ? q : "";
  return (
    <div className="chat-page">
      <div className="page-intro">
        <h1>Assistant d&apos;orientation</h1>
        <p>
          Posez vos questions sur les formations, l&apos;admission et les frais. Les réponses s&apos;appuient
          sur les documents officiels des établissements, cités sous chaque réponse.
        </p>
      </div>
      <ChatBox key={draft} initialDraft={draft} />
    </div>
  );
}
