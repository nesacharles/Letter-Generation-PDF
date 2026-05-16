import { useEffect } from "react";
import styles from "./PdfModal.module.css";

export default function PdfModal({ url, filename, onClose }) {
  // Close on Escape key
  useEffect(() => {
    function handleKey(e) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose]);

  // Prevent body scroll while modal is open
  useEffect(() => {
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = ""; };
  }, []);

  return (
    <div
      className={styles.overlay}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      role="dialog"
      aria-modal="true"
      aria-label="PDF Preview"
    >
      <div className={styles.modal}>
        <div className={styles.toolbar}>
          <div className={styles.toolbarLeft}>
            <span className={styles.pdfIcon}>📄</span>
            <span className={styles.filename}>{filename}</span>
          </div>
          <div className={styles.toolbarRight}>
            <a
              href={url}
              download={filename}
              className={styles.downloadBtn}
              title="Download PDF"
            >
              ⬇ Download
            </a>
            <button
              className={styles.closeBtn}
              onClick={onClose}
              aria-label="Close preview"
              title="Close (Esc)"
            >
              ✕
            </button>
          </div>
        </div>

        <div className={styles.viewer}>
          <iframe
            src={url}
            className={styles.iframe}
            title="PDF Preview"
          />
        </div>
      </div>
    </div>
  );
}
