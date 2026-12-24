"""Masked provider key dialog. Keys are saved only when the user presses Save."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,QDialog,QFormLayout,QHBoxLayout,QLabel,QLineEdit,
    QMessageBox,QPushButton,QVBoxLayout,
)
from aria.ai.cloud_planner import CloudPlannerBrain,ProviderKeyStore,PROVIDERS
from aria.ai.ollama import OllamaBrain

class ProviderSettingsDialog(QDialog):
    def __init__(self, agent, parent=None):
        super().__init__(parent)
        self.agent=agent
        self.keys=ProviderKeyStore()
        self.setWindowTitle("ARIA AI Provider & API Key")
        self.setMinimumWidth(430)
        layout=QVBoxLayout(self)
        note=QLabel("Local Ollama stays the default. Cloud planning is optional: the selected provider receives your text prompt and may charge for usage. Keys remain in Windows Credential Manager.")
        note.setWordWrap(True)
        layout.addWidget(note)
        form=QFormLayout()
        self.provider=QComboBox()
        self.provider.addItem("Local Ollama (no API key)","local")
        for code,(label,_) in PROVIDERS.items(): self.provider.addItem(label,code)
        self.model=QLineEdit()
        self.model.setPlaceholderText("Provider model ID (required for cloud)")
        self.key=QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Enter the provider API key yourself")
        form.addRow("AI provider",self.provider)
        form.addRow("Model",self.model)
        form.addRow("API key",self.key)
        layout.addLayout(form)
        self.status=QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row=QHBoxLayout()
        self.save_button=QPushButton("Save key securely")
        self.remove_button=QPushButton("Remove saved key")
        row.addWidget(self.save_button);row.addWidget(self.remove_button)
        layout.addLayout(row)
        apply=QPushButton("Use selected AI for planning")
        close=QPushButton("Close")
        layout.addWidget(apply);layout.addWidget(close)
        self.provider.currentIndexChanged.connect(self.refresh_provider)
        self.save_button.clicked.connect(self.save_key)
        self.remove_button.clicked.connect(self.remove_key)
        apply.clicked.connect(self.apply_provider)
        close.clicked.connect(self.reject)
        self.refresh_provider()

    def provider_code(self): return self.provider.currentData()

    def refresh_provider(self,*_):
        code=self.provider_code()
        self.key.clear()
        self.key.setEnabled(code!="local")
        self.model.setEnabled(code!="local")
        self.save_button.setEnabled(code!="local")
        self.remove_button.setEnabled(code!="local")
        self.status.setText("No cloud key needed." if code=="local" else ("Saved key exists; value is hidden." if self.keys.has(code) else "No saved key found for this provider."))

    def save_key(self):
        try:
            self.keys.save(self.provider_code(),self.key.text())
            self.status.setText("Saved in Windows Credential Manager. Not sent or tested.")
        except (ValueError,RuntimeError):
            self.status.setText("Key not saved. Check the input and secure storage.")
        finally:
            self.key.clear()

    def remove_key(self):
        if QMessageBox.question(self,"Remove key?","Remove the selected provider key from Windows Credential Manager?")==QMessageBox.StandardButton.Yes:
            try: self.keys.remove(self.provider_code());self.status.setText("Key removed.")
            except (ValueError,RuntimeError): self.status.setText("Could not remove key.")
        self.key.clear()

    def apply_provider(self):
        code=self.provider_code()
        if code=="local":
            self.agent.select_planner_brain(OllamaBrain())
            self.status.setText("Local Ollama selected.")
            return
        if not self.keys.has(code):
            self.status.setText("Save the selected provider key first.")
            return
        try:
            brain=CloudPlannerBrain(code,self.model.text().strip(),self.keys)
        except ValueError:
            self.status.setText("Enter a valid model ID from the provider.")
            return
        if QMessageBox.question(self,"Use cloud model?","The selected provider will receive text instructions and may charge per request. No automatic fallback. Continue?")!=QMessageBox.StandardButton.Yes:
            return
        self.agent.select_planner_brain(brain)
        self.status.setText("Cloud text planner selected for this session. No request sent yet.")

