import { useState, useRef } from "react";
import styles from "./LetterForm.module.css";

const MAX_DOCX_MB = 20;

export default function LetterForm({ onSuccess }) {
  const [templateFile, setTemplateFile] = useState(null);
  const [xmlMode, setXmlMode] = useState("paste"); // "paste" | "file"
  const [xmlText, setXmlText] = useState("");
  const [xmlFile, setXmlFile] = useState(null);
  const [memberId, setMemberId] = useState("");
  const [status, setStatus] = useState("idle"); // "idle" | "loading" | "error"
  const [errorMsg, setErrorMsg] = useState("");
  const [result, setResult] = useState(null);
  const templateInputRef = useRef(null);
  const xmlFileInputRef = useRef(null);

  function handleTemplateDrop(e) {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file) pickTemplate(file);
  }

  function pickTemplate(file) {
    if (!file.name.endsWith(".docx")) {
      setErrorMsg("Please upload a .docx file.");
      return;
    }
    if (file.size > MAX_DOCX_MB * 1024 * 1024) {
      setErrorMsg(`Template must be under ${MAX_DOCX_MB} MB.`);
      return;
    }
    setErrorMsg("");
    setTemplateFile(file);
  }

  async function handleXmlFileChange(e) {
    const file = e.target.files[0];
    if (!file) return;
    setXmlFile(file);
    const text = await file.text();
    setXmlText(text);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setErrorMsg("");
    setResult(null);

    if (!templateFile) {
      setErrorMsg("Please upload a Word template (.docx).");
      return;
    }

    const xmlContent = xmlText.trim();
    if (!xmlContent) {
      setErrorMsg("Please provide XML data (paste or upload a file).");
      return;
    }

    const form = new FormData();
    form.append("word_template", templateFile);
    form.append("xml_data", xmlContent);
    if (memberId.trim()) form.append("member_id", memberId.trim());

    setStatus("loading");

    try {
      const res = await fetch("/generate-letter/upload", {
        method: "POST",
        body: form,
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || `Server error ${res.status}`);
      }

      setResult(data);
      setStatus("idle");
      onSuccess(data.pdf_filename);
    } catch (err) {
      setStatus("error");
      setErrorMsg(err.message || "An unexpected error occurred.");
    }
  }

  const isLoading = status === "loading";

  return (
    <form className={styles.card} onSubmit={handleSubmit} noValidate>
      <h2 className={styles.cardTitle}>Generate Letter</h2>

      {/* Word Template */}
      <section className={styles.field}>
        <label className={styles.label}>
          Word Template <span className={styles.required}>*</span>
        </label>
        <div
          className={`${styles.dropzone} ${templateFile ? styles.dropzoneFilled : ""}`}
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleTemplateDrop}
          onClick={() => templateInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === "Enter" && templateInputRef.current?.click()}
        >
          <input
            ref={templateInputRef}
            type="file"
            accept=".docx"
            className={styles.hiddenInput}
            onChange={(e) => e.target.files[0] && pickTemplate(e.target.files[0])}
          />
          {templateFile ? (
            <div className={styles.fileChosen}>
              <span className={styles.fileIcon}>📄</span>
              <span className={styles.fileName}>{templateFile.name}</span>
              <button
                type="button"
                className={styles.clearBtn}
                onClick={(e) => {
                  e.stopPropagation();
                  setTemplateFile(null);
                  templateInputRef.current.value = "";
                }}
              >
                ✕
              </button>
            </div>
          ) : (
            <div className={styles.dropPrompt}>
              <span className={styles.uploadIcon}>⬆</span>
              <p>Drag & drop or <u>browse</u></p>
              <p className={styles.hint}>.docx files only</p>
            </div>
          )}
        </div>
      </section>

      {/* XML Data */}
      <section className={styles.field}>
        <label className={styles.label}>
          XML Data <span className={styles.required}>*</span>
        </label>
        <div className={styles.xmlTabs}>
          <button
            type="button"
            className={`${styles.tab} ${xmlMode === "paste" ? styles.tabActive : ""}`}
            onClick={() => setXmlMode("paste")}
          >
            Paste XML
          </button>
          <button
            type="button"
            className={`${styles.tab} ${xmlMode === "file" ? styles.tabActive : ""}`}
            onClick={() => setXmlMode("file")}
          >
            Upload file
          </button>
        </div>

        {xmlMode === "paste" ? (
          <textarea
            className={styles.textarea}
            placeholder="<root>&#10;  <FirstName>Jane</FirstName>&#10;  ...&#10;</root>"
            value={xmlText}
            onChange={(e) => setXmlText(e.target.value)}
            rows={10}
            spellCheck={false}
          />
        ) : (
          <div className={styles.xmlFileRow}>
            <input
              ref={xmlFileInputRef}
              type="file"
              accept=".xml,text/xml"
              className={styles.hiddenInput}
              onChange={handleXmlFileChange}
            />
            <button
              type="button"
              className={styles.browseBtn}
              onClick={() => xmlFileInputRef.current?.click()}
            >
              Choose XML file
            </button>
            <span className={styles.xmlFileName}>
              {xmlFile ? xmlFile.name : "No file chosen"}
            </span>
          </div>
        )}

        {xmlMode === "file" && xmlText && (
          <details className={styles.xmlPreview}>
            <summary>Preview</summary>
            <pre>{xmlText.slice(0, 800)}{xmlText.length > 800 ? "\n…" : ""}</pre>
          </details>
        )}
      </section>

      {/* Member ID */}
      <section className={styles.field}>
        <label className={styles.label}>Member ID <span className={styles.optional}>(optional)</span></label>
        <input
          type="text"
          className={styles.input}
          placeholder="e.g. member-001"
          value={memberId}
          onChange={(e) => setMemberId(e.target.value)}
        />
      </section>

      {/* Error */}
      {errorMsg && (
        <div className={styles.error} role="alert">
          <span>⚠</span> {errorMsg}
        </div>
      )}

      {/* Result summary */}
      {result && (
        <div className={styles.success}>
          <span>✓</span> Generated — {result.placeholders_filled} placeholder
          {result.placeholders_filled !== 1 ? "s" : ""} filled
          {result.placeholders_missing?.length > 0 && (
            <span className={styles.missing}>
              {" "}· missing: {result.placeholders_missing.join(", ")}
            </span>
          )}
        </div>
      )}

      {/* Submit */}
      <button
        type="submit"
        className={styles.submitBtn}
        disabled={isLoading}
      >
        {isLoading ? (
          <span className={styles.spinner} />
        ) : (
          "Generate PDF"
        )}
      </button>
    </form>
  );
}
