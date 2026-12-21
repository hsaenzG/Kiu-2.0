/** Contenido de la pagina principal de Kiu 2.0 (espanol). */

/**
 * Tagline PROVISIONAL: una de las direcciones de Branding.md ("Tagline territory").
 * La guia indica que la frase final aun no esta decidida.
 */
export const TAGLINE = { lead: "Entiende la nube.", accent: "Construye mejor." };

/** Pilares de mensaje de Branding.md (Understand, Compare, Verify, Build, Connect). */
export const PILLARS = ["Entender", "Comparar", "Verificar", "Construir", "Conectar"];

export const NAV_LINKS = [
  { title: "Inicio", to: "/#home" },
  { title: "Funcionalidades", to: "/#features" },
  { title: "Cómo usarlo", to: "/#usar" },
  { title: "MCP", to: "/#mcp" },
  { title: "Roadmap", to: "/#roadmap" },
];

export interface Feature {
  tool: string;
  title: string;
  description: string;
  example: string;
}

/** Cada funcionalidad corresponde a una herramienta real del servidor MCP de Kiu. */
export const FEATURES: Feature[] = [
  {
    tool: "kiu_search_knowledge",
    title: "Busca en el conocimiento cloud",
    description: "Encuentra fragmentos de documentación con su proveedor, enlace y fecha de consulta.",
    example: "¿Qué es Amazon Bedrock?",
  },
  {
    tool: "kiu_explain_service",
    title: "Explica y compara servicios",
    description: "Compara un mismo servicio entre AWS, Google Cloud y Microsoft Learn.",
    example: "Compara Lambda en AWS, Google Cloud y Azure",
  },
  {
    tool: "kiu_validate_plan",
    title: "Revisa tus planes de infraestructura",
    description:
      "Detecta riesgos comunes: credenciales en texto plano, acceso público, 0.0.0.0/0, permisos de administrador y operaciones destructivas. Es una guía, no reemplaza una revisión de seguridad.",
    example: "Revisa mi plan: bucket S3 público con acceso 0.0.0.0/0",
  },
  {
    tool: "kiu_get_architecture",
    title: "Conoce cómo está construido Kiu",
    description: "Consulta la arquitectura documentada de Kiu 2.0: agente, herramientas, datos y observabilidad.",
    example: "¿Cómo está construido Kiu 2.0?",
  },
  {
    tool: "kiu_list_sources",
    title: "Verifica las fuentes",
    description: "Revisa qué proveedores respaldan las respuestas, su versión y la fecha de sincronización.",
    example: "¿Qué fuentes usas?",
  },
  {
    tool: "kiu_docs_search",
    title: "Busca en la documentación oficial",
    description:
      "Consulta en vivo la documentación oficial de AWS, Google Cloud o Azure y devuelve fragmentos con su enlace.",
    example: "¿Cómo funciona Aurora PostgreSQL Serverless?",
  },
  {
    tool: "kiu_docs_read",
    title: "Lee una página de documentación",
    description: "Abre la página completa (recortada) de un resultado de la búsqueda cuando el fragmento no basta.",
    example: "Lee la página de concurrencia de Cloud Run",
  },
];

export interface ChatFeature {
  label: string;
  title: string;
  description: string;
}

/** Funciones que ya estan en el chat y no son herramientas del servidor MCP. */
export const CHAT_FEATURES: ChatFeature[] = [
  {
    label: "kiu_web_search",
    title: "Busca en la web con citas",
    description:
      "Para tecnologías o novedades recientes que no están en la documentación, Kiu busca en la web y cita las fuentes. Solo está en el chat.",
  },
  {
    label: "Streaming",
    title: "Respuestas en tiempo real",
    description:
      "Ves la respuesta mientras se escribe, sabes cuándo Kiu consulta la documentación o la web, y puedes detenerla cuando quieras.",
  },
  {
    label: "Markdown y código",
    title: "Tablas, listas y código",
    description:
      "Las respuestas muestran tablas, listas y bloques de código con resaltado de sintaxis y botón para copiar.",
  },
  {
    label: "Conectar por MCP",
    title: "Conecta tu editor desde el chat",
    description:
      "Con tu sesión iniciada, copia la URL del servidor, la configuración y tu token sin mostrarlo en pantalla.",
  },
];

export const PRINCIPLES = [
  {
    title: "Neutral frente al proveedor",
    description: "Kiu representa conceptos y decisiones, no una nube específica. Compara con evidencia, sin casarse con nadie.",
  },
  {
    title: "Una sesión, un entorno aislado",
    description:
      "Cada conversación corre en su propio microVM de Amazon Bedrock AgentCore Runtime. Tu historial no comparte proceso con el de nadie más.",
  },
  {
    title: "Solo lectura, con control humano",
    description: "Kiu consulta y diagnostica. No crea, modifica ni borra recursos: las decisiones siguen siendo tuyas.",
  },
  {
    title: "Respuestas con fuente",
    description: "Cada respuesta cita proveedor, enlace y fecha, separa hechos de inferencias y te dice cuándo no tiene una fuente.",
  },
  {
    title: "Gratis para la comunidad",
    description:
      "Capa gratuita con hasta 50 consultas. Más adelante llegará un plan Pro, sin quitar el acceso comunitario.",
  },
];

export const CHAT_STEPS = [
  "Crea tu cuenta con tu correo y confirma el código de verificación que te enviamos.",
  "Abre el chat y escribe tu pregunta en español o en tu idioma.",
  "Sigue la conversación: Kiu recuerda lo que hablaron mientras la sesión esté activa (hasta 15 minutos sin actividad).",
];

export const MCP_STEPS = [
  "Ingresa o crea tu cuenta en el chat: es el mismo usuario para el chat y para MCP.",
  "Copia tu token de acceso aquí abajo, o con el botón Conectar por MCP del chat (dura 1 hora), y guárdalo en una variable de entorno: export KIU_TOKEN=\"...\"",
  "Agrega Kiu a tu cliente MCP con la configuración de la derecha y reinícialo. Kiro: .kiro/settings/mcp.json. Si tu editor es una app de escritorio y no ve la variable, usa el botón que copia la configuración con tu token incluido.",
];

/**
 * Configuracion de un cliente MCP remoto (formato url + headers, p. ej. Kiro).
 * Sin `token` usa la variable KIU_TOKEN. Las apps de escritorio no heredan las variables de la
 * terminal: si falta el header, el servidor responde 401 y el cliente intenta OAuth (que Cognito
 * no soporta). Con `token` el header va completo y el cliente no necesita variables.
 */
export const mcpRemoteConfig = (url: string, token?: string) => `{
  "mcpServers": {
    "kiu": {
      "url": "${url || "https://<endpoint-de-kiu>/invocations"}",
      "headers": {
        "Authorization": "Bearer ${token ?? "\${KIU_TOKEN}"}"
      }
    }
  }
}`;

export interface RoadmapItem {
  phase: string;
  title: string;
  status: "now" | "next";
  items: string[];
}

export const ROADMAP: RoadmapItem[] = [
  {
    phase: "Ahora",
    title: "Agente multi-cloud",
    status: "now",
    items: [
      "Chat web con login, sesiones aisladas y respuestas en streaming",
      "Documentación oficial en vivo de AWS, Google Cloud y Azure",
      "Búsqueda web con citas (solo en el chat)",
      "Servidor MCP remoto con 7 herramientas de solo lectura",
      "Alcance acotado a desarrollo de aplicaciones y nube",
    ],
  },
  {
    phase: "Siguiente",
    title: "Más fuentes y control",
    status: "next",
    items: [
      "Búsqueda de recursos en vivo, solo lectura",
      "Límites por usuario también en el servidor MCP",
      "Contract tests públicos",
    ],
  },
  {
    phase: "Después",
    title: "OAuth para MCP y plan Pro",
    status: "next",
    items: [
      "Inicio de sesión automático (OAuth) desde clientes MCP, sin copiar el token",
      "Plan Pro con modelos de última generación",
      "Aprobación humana antes de cualquier acción que modifique recursos",
    ],
  },
];
