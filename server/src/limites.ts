import type { FastifyError, FastifyReply, FastifyRequest } from 'fastify'
import { ZodError } from 'zod'

// Limites de uso e tratamento de erros comuns a todas as rotas.
export const LIMITE_POR_MINUTO = 300
// Rotas de cálculo custam processador: teto próprio, menor.
export const LIMITE_CALCULO = { rateLimit: { max: 60, timeWindow: '1 minute' } }

export function tratarErro(err: FastifyError, req: FastifyRequest, reply: FastifyReply) {
  if (err instanceof ZodError) {
    const details = err.issues.map(({ path, message }) => ({ path: path.join('.'), message }))
    return reply.code(400).send({ error: 'bad_request', message: 'Corpo inválido.', details })
  }
  // Erros do cliente já identificados pelo Fastify (corpo malformado, limite excedido...).
  if (err.statusCode && err.statusCode >= 400 && err.statusCode < 500) return reply.send(err)
  // O motivo fica no log; a resposta não revela estrutura interna.
  req.log.error({ err }, 'erro não tratado')
  return reply.code(500).send({ error: 'internal_error', message: 'Erro interno.' })
}
