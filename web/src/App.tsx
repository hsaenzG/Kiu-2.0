import { lazy, Suspense } from "react";
import { AuthProvider } from "./auth-context";
import { Footer } from "./components/Footer";
import { Navbar } from "./components/Navbar";
import { Landing } from "./pages/Landing";
import { useLocation, useScrollToHash } from "./router";

// El chat arrastra Markdown y resaltado de sintaxis: se carga solo al entrar a /chat.
const ChatPage = lazy(() => import("./pages/ChatPage").then((m) => ({ default: m.ChatPage })));

function Routes() {
  const { path, hash } = useLocation();
  useScrollToHash(path, hash);

  const onChat = path === "/chat" || path === "/chat/";
  return (
    <>
      <Navbar />
      {onChat ? (
        <Suspense fallback={<p className="loading">Cargando…</p>}>
          <ChatPage />
        </Suspense>
      ) : (
        <Landing />
      )}
      {!onChat && <Footer />}
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Routes />
    </AuthProvider>
  );
}
