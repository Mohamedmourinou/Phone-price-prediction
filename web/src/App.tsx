import { useEffect, useState } from "react";
import Advisor from "./pages/Advisor";
import Model from "./pages/Model";
import PhonePage from "./pages/PhonePage";

// Hash routes: #/, #/t/<id>, #/modele
function useRoute(): string {
  const [route, setRoute] = useState(() => window.location.hash.slice(1) || "/");
  useEffect(() => {
    const update = () => {
      setRoute(window.location.hash.slice(1) || "/");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

export default function App() {
  const route = useRoute();
  const phone = route.match(/^\/t\/(\d+)$/);

  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/">
          <span className="logo">◱</span>
          <span>
            <strong>Conseiller smartphone</strong>
            <small>dites ce que vous cherchez, le modèle estime le juste prix</small>
          </span>
        </a>
        <nav>
          <a href="#/" className={route === "/" || phone ? "active" : ""}>
            Conseiller
          </a>
          <a href="#/modele" className={route === "/modele" ? "active" : ""}>
            Le modèle
          </a>
        </nav>
      </header>
      <main>{phone ? <PhonePage id={phone[1]} /> : route === "/modele" ? <Model /> : <Advisor />}</main>
      <footer>
        Caractéristiques et prix de lancement : PhoneDB (via Hugging Face). Prix convertis en euros (taux BCE 2024) et
        transposés au marché européen par le modèle : ce sont des estimations, pas des prix de vente actuels.
      </footer>
    </>
  );
}
