{{- define "app.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "app.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- define "app.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" -}}
{{- end -}}

{{- define "app.labels" -}}
helm.sh/chart: {{ include "app.chart" . }}
app.kubernetes.io/name: {{ include "app.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "app.selectorLabels" -}}
app.kubernetes.io/name: {{ include "app.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "app.podLabels" -}}
{{- include "app.selectorLabels" . }}
{{- with .Values.podLabels }}
{{ toYaml . | nindent 0 }}
{{- end }}
{{- end -}}

{{- define "app.deploymentName" -}}
{{- if .Values.deploymentNameOverride -}}
{{- .Values.deploymentNameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- include "app.fullname" . -}}
{{- end -}}
{{- end -}}

{{- define "app.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "app.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{- define "app.configMapName" -}}
{{- if .Values.configMap.existingName -}}
{{- .Values.configMap.existingName -}}
{{- else if .Values.configMap.create -}}
{{- $defaultName := printf "%s-config" (include "app.fullname" .) -}}
{{- default $defaultName .Values.configMap.nameOverride -}}
{{- else -}}
{{- "" -}}
{{- end -}}
{{- end -}}

{{- define "app.secretName" -}}
{{- if .Values.secret.existingName -}}
{{- .Values.secret.existingName -}}
{{- else if .Values.secret.create -}}
{{- $defaultName := printf "%s-secret" (include "app.fullname" .) -}}
{{- default $defaultName .Values.secret.nameOverride -}}
{{- else -}}
{{- "" -}}
{{- end -}}
{{- end -}}

{{- define "app.namespace" -}}
{{- if .Values.namespaceOverride -}}
{{- .Values.namespaceOverride -}}
{{- else -}}
{{- .Release.Namespace -}}
{{- end -}}
{{- end -}}

{{- define "app.keyVaultSecretProviderClassName" -}}
{{- if .Values.keyVault.secretProviderClassName -}}
{{- .Values.keyVault.secretProviderClassName | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-akv" (include "app.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "app.keyVaultVolumeName" -}}
{{- printf "%s-akv" (include "app.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "app.keyVaultSecretName" -}}
{{- if .Values.keyVault.secretObjects.secretName -}}
{{- .Values.keyVault.secretObjects.secretName | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-akv" (include "app.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "app.persistenceClaimName" -}}
{{- if .Values.persistence.existingClaim -}}
{{- .Values.persistence.existingClaim | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-data" (include "app.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "app.persistenceVolumeName" -}}
{{- if .Values.persistence.volumeName -}}
{{- .Values.persistence.volumeName | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-storage" (include "app.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
