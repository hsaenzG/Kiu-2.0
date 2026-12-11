import { AuthProvider } from "./auth-context";
import { Footer } from "./components/Footer";
import { Navbar } from "./components/Navbar";
import { ChatPage } from "./pages/ChatPage";
import { Landing } from "./pages/Landing";
import { useLocation, useScrollToHash } from "./router";

function Routes() {
  const { path, hash } = useLocation();
  useScrollToHash(path, hash);

  const onChat = path === "/chat" || path === "/chat/";
  return (
    <>
      <Navbar />
      {onChat ? <ChatPage /> : <Landing />}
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
