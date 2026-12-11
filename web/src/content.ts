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
  "Copia tu token de acceso aquí abajo (dura 1 hora) y guárdalo en una variable de entorno: export KIU_TOKEN=\"...\"",
  "Agrega Kiu a tu cliente MCP con la configuración de la derecha y reinícialo. Kiro: .kiro/settings/mcp.json.",
];

/** Configuracion de un cliente MCP remoto (formato url + headers, p. ej. Kiro). */
export const mcpRemoteConfig = (url: string) => `{
  "mcpServers": {
    "kiu": {
      "url": "${url || "https://<endpoint-de-kiu>/invocations"}",
      "headers": {
        "Authorization": "Bearer \${KIU_TOKEN}"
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
    title: "Agente mínimo",
    status: "now",
    items: [
      "Chat web con login y sesiones aisladas",
      "7 herramientas de solo lectura",
      "Servidor MCP remoto (AgentCore Runtime) y local",
      "Catálogo curado de AWS, Google Cloud y Microsoft Learn",
    ],
  },
  {
    phase: "Siguiente",
    title: "Conectores en vivo",
    status: "next",
    items: ["Documentación consultada en tiempo real", "Búsqueda y validación ampliadas", "Contract tests públicos"],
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
