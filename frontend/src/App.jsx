import { useState } from "react";
import LetterForm from "./components/LetterForm.jsx";
import PdfModal from "./components/PdfModal.jsx";
import styles from "./App.module.css";

export default function App() {
  const [pdfUrl, setPdfUrl] = useState(null);
  const [pdfFilename, setPdfFilename] = useState("");

  function handleSuccess(filename) {
    setPdfFilename(filename);
    setPdfUrl(`/letters/${filename}`);
  }

  function handleClose() {
    setPdfUrl(null);
    setPdfFilename("");
  }

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={styles.headerInner}>
          <span className={styles.logo}>⚕</span>
          <div>
            <h1 className={styles.title}>Healthcare Letter Generator</h1>
            <p className={styles.subtitle}>
              Upload a Word template and XML data to generate a print-ready PDF
            </p>
          </div>
        </div>
      </header>

      <main className={styles.main}>
        <LetterForm onSuccess={handleSuccess} />
      </main>

      {pdfUrl && (
        <PdfModal url={pdfUrl} filename={pdfFilename} onClose={handleClose} />
      )}
    </div>
  );
}
