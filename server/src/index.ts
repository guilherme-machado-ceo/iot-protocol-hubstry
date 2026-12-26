import Fastify from 'fastify'
import cors from '@fastify/cors'
import helmet from '@fastify/helmet'
import rateLimit from '@fastify/rate-limit'
import swagger from '@fastify/swagger'
import swaggerUi from '@fastify/swagger-ui'
import { healthRoutes } from './routes/health'
import { harmonicRoutes } from './routes/harmonic'
import { deviceRoutes } from './routes/devices'
import { liveRoutes } from './routes/live'
import { disconnectPrisma } from './db'
import { LIMITE_POR_MINUTO, tratarErro } from './limites'

const server = Fastify({
  logger: {
    level: process.env.LOG_LEVEL ?? 'info',
  },
  // Só saltos de rede interna (o balanceador) são confiáveis. req.ip passa a ser o
  // endereço público que ele registrou, e o cliente não consegue forjar outro.
  trustProxy: 'loopback, linklocal, uniquelocal',
})

// CORS: em produção a origem precisa ser explícita (CORS_ORIGIN).
// Aceita lista separada por vírgula. Sem a variável, só libera tudo fora de produção.
function resolveCorsOrigin(): string | string[] | boolean {
  const raw = process.env.CORS_ORIGIN?.trim()
  if (raw) {
    const origins = raw.split(',').map((o) => o.trim()).filter(Boolean)
    return origins.length === 1 ? origins[0] : origins
  }
  if (process.env.NODE_ENV === 'production') {
    throw new Error('CORS_ORIGIN é obrigatória em produção (ex.: https://nautam.hubstry.dev)')
  }
  return true
}

export async function build() {
  server.setErrorHandler(tratarErro)
  // Limite por endereço de origem, na memória de cada tarefa. As sondas do
  // balanceador ficam de fora: recusá-las derrubaria um serviço saudável.
  await server.register(rateLimit, {
    max: LIMITE_POR_MINUTO,
    timeWindow: '1 minute',
    allowList: (req) => req.routeOptions.url === '/api/livez' || req.routeOptions.url === '/api/readyz',
  })
  await server.register(helmet)
  await server.register(cors, {
    origin: resolveCorsOrigin(),
  })

  await server.register(swagger, {
    openapi: {
      info: {
        title: 'Harmonic IoT Protocol API',
        description: 'REST API for the Harmonic IoT Protocol server',
        version: '1.0.0',
      },
      components: {
        securitySchemes: {
          apiKey: { type: 'apiKey', in: 'header', name: 'x-api-key' },
        },
      },
      security: [{ apiKey: [] }],
      tags: [
        { name: 'health', description: 'Health and readiness endpoints' },
        { name: 'harmonic', description: 'Harmonic protocol simulation' },
        { name: 'devices', description: 'Device registration and management' },
        { name: 'live', description: 'Nautam Live: dados públicos reais pelo protocolo HPM 1.0' },
      ],
    },
  })

  await server.register(swaggerUi, {
    routePrefix: '/docs',
  })

  // Raiz leva ao painel público do Nautam Live; a documentação segue em /docs.
  server.get('/', { schema: { hide: true } }, async (_req, reply) => reply.redirect('/live'))

  await server.register(healthRoutes, { prefix: '/api' })
  await server.register(harmonicRoutes, { prefix: '/api/harmonic' })
  await server.register(deviceRoutes, { prefix: '/api/devices' })
  await server.register(liveRoutes)

  return server
}

async function main() {
  let app: Awaited<ReturnType<typeof build>>
  try {
    app = await build()
  } catch (err) {
    server.log.error(err)
    process.exit(1)
  }
  const port = parseInt(process.env.PORT ?? '3001', 10)
  const host = process.env.HOST ?? '0.0.0.0'

  // Encerramento gracioso: o ECS envia SIGTERM antes de parar a tarefa.
  // Cada etapa é tentada mesmo que a anterior falhe; o código de saída só é 0
  // se todas concluírem sem erro.
  for (const signal of ['SIGTERM', 'SIGINT'] as const) {
    process.once(signal, async () => {
      app.log.info(`${signal} recebido, encerrando`)
      let exitCode = 0
      try {
        await app.close()
      } catch (err) {
        exitCode = 1
        app.log.error({ err }, 'falha ao fechar o servidor HTTP')
      }
      try {
        await disconnectPrisma()
      } catch (err) {
        exitCode = 1
        app.log.error({ err }, 'falha ao desconectar o Prisma')
      }
      process.exit(exitCode)
    })
  }

  try {
    await app.listen({ port, host })
    app.log.info(`Server listening on ${host}:${port}`)
    app.log.info(`Swagger docs at http://${host}:${port}/docs`)
  } catch (err) {
    app.log.error(err)
    process.exit(1)
  }
}

// Nos testes (vitest), o módulo é importado só para montar o app, sem abrir porta.
if (!process.env.VITEST) void main()
