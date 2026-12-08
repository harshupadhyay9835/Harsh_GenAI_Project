import React, { useState, useRef, useEffect } from 'react'

interface QueryResponse {
  sql: string
  explanation: string
  confidence: number
  tables_used: string[]
  warnings: string[]
  clarification_needed: boolean
  clarification_question?: string
  execution_result?: {
    success: boolean
    data: Record<string, unknown>[]
    columns: string[]
    row_count: number
    execution_time_ms: number
    error?: string
    statement_type?: string
  }
}

interface SchemaInfo {
  schema: string
  tables: string[]
}

interface Message {
  id: number
  type: 'user' | 'assistant' | 'clarification' | 'error'
  question?: string
  response?: QueryResponse
  error?: string
}

function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [schema, setSchema] = useState<SchemaInfo | null>(null)
  const [showSchema, setShowSchema] = useState(false)
  const [activeTab, setActiveTab] = useState<'chat' | 'schema' | 'history'>('chat')
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  useEffect(() => {
    fetch('/api/schema')
      .then(res => res.json())
      .then(data => setSchema(data))
      .catch(console.error)
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || loading) return

    const question = input.trim()
    setInput('')
    setLoading(true)

    const userMessage: Message = { id: Date.now(), type: 'user', question }
    setMessages(prev => [...prev, userMessage])

    try {
      const response = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, execute: true })
      })

      const data: QueryResponse = await response.json()

      if (!response.ok) {
        throw new Error(data.explanation || 'Query failed')
      }

      let message: Message
      if (data.clarification_needed) {
        message = {
          id: Date.now(),
          type: 'clarification',
          question,
          response: data
        }
      } else {
        message = {
          id: Date.now(),
          type: 'assistant',
          question,
          response: data
        }
      }
      setMessages(prev => [...prev, message])
    } catch (err) {
      const errorMessage: Message = {
        id: Date.now(),
        type: 'error',
        question,
        error: err instanceof Error ? err.message : 'Unknown error'
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setLoading(false)
      textareaRef.current?.focus()
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const handleQuickAction = (action: string) => {
    setInput(action)
    // Create a synthetic submit event
    handleSubmit({ preventDefault: () => {}, currentTarget: null } as unknown as React.FormEvent)
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex flex-col">
      {/* Header */}
      <header className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white">NL2SQL</h1>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-500 dark:text-gray-400 hidden sm:inline">
              Natural Language → PostgreSQL
            </span>
            <button
              onClick={() => setShowSchema(!showSchema)}
              className={`btn btn-secondary text-sm ${showSchema ? 'bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300' : ''}`}
            >
              📋 Schema
            </button>
          </div>
        </div>
      </header>

      {/* Tab Navigation */}
      <nav className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 px-6">
        <div className="max-w-6xl mx-auto flex gap-1">
          <button
            onClick={() => setActiveTab('chat')}
            className={`btn text-sm py-2 px-4 ${activeTab === 'chat' ? 'btn-primary' : 'btn-secondary'}`}
          >
            💬 Chat
          </button>
          <button
            onClick={() => setActiveTab('schema')}
            className={`btn text-sm py-2 px-4 ${activeTab === 'schema' ? 'btn-primary' : 'btn-secondary'}`}
          >
            📊 Schema
          </button>
          <button
            onClick={() => setActiveTab('history')}
            className={`btn text-sm py-2 px-4 ${activeTab === 'history' ? 'btn-primary' : 'btn-secondary'}`}
          >
            🕐 History
          </button>
        </div>
      </nav>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-6 py-6 overflow-y-auto">
        {activeTab === 'chat' && (
          <ChatView
            messages={messages}
            loading={loading}
            scrollToBottom={scrollToBottom}
            messagesEndRef={messagesEndRef}
          />
        )}

        {activeTab === 'schema' && (
          <SchemaView schema={schema} />
        )}

        {activeTab === 'history' && (
          <HistoryView messages={messages} />
        )}
      </main>

      {/* Input Area - only show in chat tab */}
      {activeTab === 'chat' && (
        <footer className="bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700 px-6 py-4">
          <div className="max-w-6xl mx-auto">
            <QuickActions onActionClick={handleQuickAction} />
            <form onSubmit={handleSubmit} className="flex gap-3 mt-3">
              <textarea
                ref={textareaRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask a question... (Shift+Enter for new line)"
                rows={1}
                className="input flex-1 resize-none min-h-[44px] max-h-32"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={loading || !input.trim()}
                className="btn btn-primary h-[44px] flex-shrink-0"
              >
                {loading ? 'Generating...' : 'Send'}
              </button>
            </form>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-2 text-center">
              Press Enter to send, Shift+Enter for new line
            </p>
          </div>
        </footer>
      )}
    </div>
  )
}

function MessageComponent({ message }: { message: Message }) {
  const isUser = message.type === 'user'

  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      <div
        className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
          isUser
            ? 'bg-blue-100 dark:bg-blue-900 text-blue-600 dark:text-blue-400'
            : 'bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-400'
        }`}
      >
        {isUser ? (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
          </svg>
        ) : (
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
          </svg>
        )}
      </div>

      <div className={`flex-1 ${isUser ? 'text-right' : ''}`}>
        {message.question && (
          <div
            className={`inline-block max-w-[80%] px-4 py-2 rounded-2xl ${
              isUser
                ? 'bg-blue-600 text-white rounded-tr-sm'
                : 'bg-gray-100 dark:bg-gray-700 text-gray-900 dark:text-gray-100 rounded-tl-sm'
            }`}
          >
            {message.question}
          </div>
        )}

        {message.response && (
          <ResponseComponent response={message.response} isUser={isUser} />
        )}

        {message.error && (
          <div className="mt-2 inline-block max-w-[80%] px-4 py-2 rounded-2xl bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300 rounded-tl-sm">
            Error: {message.error}
          </div>
        )}

        {message.type === 'clarification' && message.response?.clarification_question && (
          <div className="mt-2 inline-block max-w-[80%] px-4 py-2 rounded-2xl bg-yellow-100 dark:bg-yellow-900 text-yellow-800 dark:text-yellow-200 rounded-tl-sm">
            ❓ {message.response.clarification_question}
          </div>
        )}
      </div>
    </div>
  )
}

function ResponseComponent({ response, isUser }: { response: QueryResponse; isUser: boolean }) {
  if (!response.sql) return null

  const stmtType = response.execution_result?.statement_type || 'SELECT'
  const isDML = ['Insert', 'Update', 'Delete', 'Create', 'Alter', 'Drop', 'TruncateTable'].includes(stmtType)

  return (
    <div className={`mt-2 max-w-[90%] ${isUser ? 'text-right' : ''}`}>
      {/* Statement Type Badge */}
      <div className={`flex flex-wrap gap-2 mt-2 ${isUser ? 'justify-end' : ''}`}>
        <span className={`px-2 py-1 text-xs rounded-full ${
          stmtType === 'Select' ? 'bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300' :
          stmtType === 'Insert' ? 'bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300' :
          stmtType === 'Update' ? 'bg-yellow-100 dark:bg-yellow-900 text-yellow-700 dark:text-yellow-300' :
          stmtType === 'Delete' ? 'bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300' :
          stmtType === 'Create' ? 'bg-purple-100 dark:bg-purple-900 text-purple-700 dark:text-purple-300' :
          stmtType === 'Alter' ? 'bg-orange-100 dark:bg-orange-900 text-orange-700 dark:text-orange-300' :
          stmtType === 'Drop' ? 'bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300' :
          'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
        }`}>
          {stmtType}
        </span>
        <span className="px-2 py-1 text-xs rounded-full bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300">
          Confidence: {(response.confidence * 100).toFixed(0)}%
        </span>
        {response.tables_used.map(t => (
          <span key={t} className="px-2 py-1 text-xs rounded-full bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
            {t}
          </span>
        ))}
      </div>

      {/* Warnings */}
      {response.warnings.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-2">
          {response.warnings.map((w, i) => (
            <span key={i} className="px-2 py-1 text-xs rounded-full bg-yellow-100 dark:bg-yellow-900 text-yellow-800 dark:text-yellow-200">
              ⚠ {w}
            </span>
          ))}
        </div>
      )}

      {/* Explanation */}
      {response.explanation && (
        <div className={`inline-block px-4 py-2 text-sm mt-2 ${
          isUser ? 'text-blue-100' : 'text-gray-600 dark:text-gray-300'
        }`}>
          {response.explanation}
        </div>
      )}

      {/* SQL Code */}
      <div className={`mt-3 ${isUser ? 'text-right' : ''}`}>
        <pre className="code-block text-left">
          <code>{response.sql}</code>
        </pre>
      </div>

      {/* Results */}
      {response.execution_result && response.execution_result.success && (
        <div className="mt-3">
          {isDML ? (
            <div className="p-4 bg-green-50 dark:bg-green-900/30 rounded-lg border border-green-200 dark:border-green-800">
              <div className="flex items-center gap-2 text-green-800 dark:text-green-300 font-medium">
                <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                </svg>
                <span>{stmtType} executed successfully</span>
              </div>
              <p className="text-sm text-green-700 dark:text-green-400 mt-1">
                {response.execution_result.row_count > 0
                  ? `Rows affected: ${response.execution_result.row_count}`
                  : 'Operation completed'}
              </p>
              {response.execution_result.execution_time_ms && (
                <p className="text-xs text-green-600 dark:text-green-500 mt-1">
                  Execution time: {response.execution_result.execution_time_ms.toFixed(1)}ms
                </p>
              )}
            </div>
          ) : (
            <ResultsTable
              data={response.execution_result.data}
              columns={response.execution_result.columns}
              rowCount={response.execution_result.row_count}
              executionTime={response.execution_result.execution_time_ms}
            />
          )}
        </div>
      )}

      {response.execution_result && !response.execution_result.success && (
        <div className="mt-3 p-3 rounded-lg bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300 text-sm">
          Error: {response.execution_result.error}
        </div>
      )}
    </div>
  )
}

function ResultsTable({
  data,
  columns,
  rowCount,
  executionTime
}: {
  data: Record<string, unknown>[]
  columns: string[]
  rowCount: number
  executionTime: number
}) {
  if (rowCount === 0) {
    return (
      <div className="mt-3 p-4 text-center text-gray-500 dark:text-gray-400 bg-gray-100 dark:bg-gray-800 rounded-lg">
        No results found
      </div>
    )
  }

  return (
    <div className="mt-3 overflow-x-auto">
      <div className="flex items-center justify-between mb-2 text-sm text-gray-500 dark:text-gray-400">
        <span>{rowCount} row{rowCount !== 1 ? 's' : ''}</span>
        <span>{executionTime.toFixed(1)}ms</span>
      </div>
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="bg-gray-100 dark:bg-gray-800">
            {columns.map(col => (
              <th key={col} className="px-3 py-2 text-left font-medium text-gray-700 dark:text-gray-300 border-b border-gray-200 dark:border-gray-700">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.slice(0, 50).map((row, i) => (
            <tr key={i} className={i % 2 === 0 ? 'bg-white dark:bg-gray-900' : 'bg-gray-50 dark:bg-gray-800'}>
              {columns.map(col => (
                <td key={col} className="px-3 py-2 border-b border-gray-100 dark:border-gray-800 text-gray-900 dark:text-gray-100">
                  {formatValue(row[col])}
                </td>
              ))}
            </tr>
          ))}
          {data.length > 50 && (
            <tr>
              <td colSpan={columns.length} className="px-3 py-2 text-center text-gray-500 dark:text-gray-400 italic">
                Showing 50 of {data.length} rows
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return 'NULL'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

// Quick Action Buttons
function QuickActions({ onActionClick }: { onActionClick: (action: string) => void }) {
  const actions = [
    { label: '📋 List all tables', query: 'Show me all tables in the database' },
    { label: '👥 Show all users', query: 'Show me all users with their emails' },
    { label: '📦 Show all products', query: 'List all products with prices and categories' },
    { label: '🛒 Show recent orders', query: 'Show me the 10 most recent orders with user names' },
    { label: '➕ Insert example', query: 'Insert a new user with email test@example.com and name Test User' },
    { label: '✏️ Update example', query: 'Update the user with email test@example.com to have name Updated User' },
    { label: '🗑️ Delete example', query: 'Delete the user with email test@example.com' },
    { label: '🏗️ Create table example', query: 'Create a new table called logs with id, message, and created_at columns' },
  ]

  return (
    <div className="flex flex-wrap gap-2">
      {actions.map((action, i) => (
        <button
          key={i}
          type="button"
          onClick={() => onActionClick(action.query)}
          className="btn btn-secondary text-xs px-3 py-1.5 whitespace-nowrap hover:bg-gray-200 dark:hover:bg-gray-600"
        >
          {action.label}
        </button>
      ))}
    </div>
  )
}

// Chat View
function ChatView({ messages, loading, scrollToBottom, messagesEndRef }: {
  messages: Message[]
  loading: boolean
  scrollToBottom: () => void
  messagesEndRef: React.RefObject<HTMLDivElement>
}) {
  useEffect(() => {
    scrollToBottom()
  }, [messages, scrollToBottom])

  return (
    <div className="space-y-6">
      {messages.length === 0 && (
        <div className="text-center text-gray-500 dark:text-gray-400 py-12">
          <p className="text-lg mb-2">Ask a question about your data</p>
          <p className="text-sm">
            Try: "Show me all orders from Alice with their products"
          </p>
        </div>
      )}

      {messages.map(msg => (
        <MessageComponent key={msg.id} message={msg} />
      ))}

      {loading && (
        <div className="flex justify-center py-4">
          <div className="flex gap-1">
            <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{animationDelay: '0ms'}} />
            <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{animationDelay: '150ms'}} />
            <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{animationDelay: '300ms'}} />
          </div>
        </div>
      )}

      <div ref={messagesEndRef} />
    </div>
  )
}

// Schema View
function SchemaView({ schema }: { schema: SchemaInfo | null }) {
  if (!schema) return <div className="text-center py-12 text-gray-500">Loading schema...</div>

  const tables = JSON.parse(schema.schema).tables

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-gray-900 dark:text-white">Database Schema</h2>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {tables.map((table: any) => (
          <div key={table.name} className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
            <h3 className="font-semibold text-gray-900 dark:text-white mb-3 flex items-center gap-2">
              <span className="text-blue-500">📄</span>
              {table.name}
            </h3>
            <div className="space-y-1 text-sm">
              {table.columns.map((col: any) => (
                <div key={col.name} className="flex items-center gap-2 text-gray-600 dark:text-gray-300">
                  <span className="font-mono text-blue-600 dark:text-blue-400">{col.name}</span>
                  <span className="text-gray-400 dark:text-gray-500">{col.type}</span>
                  {col.pk && <span className="px-1.5 py-0.5 text-xs bg-yellow-100 dark:bg-yellow-900 text-yellow-800 dark:text-yellow-200 rounded">PK</span>}
                  {col.fk && <span className="px-1.5 py-0.5 text-xs bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200 rounded">FK → {col.fk}</span>}
                  {!col.nullable && <span className="px-1.5 py-0.5 text-xs bg-red-100 dark:bg-red-900 text-red-800 dark:text-red-200 rounded">NOT NULL</span>}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// History View
function HistoryView({ messages }: { messages: Message[] }) {
  const historyMessages = messages.filter(m => m.type === 'assistant' || m.type === 'clarification' || m.type === 'error')

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-gray-900 dark:text-white">Query History ({historyMessages.length})</h2>
      {historyMessages.length === 0 ? (
        <div className="text-center py-12 text-gray-500 dark:text-gray-400">
          No queries yet. Start chatting to see history.
        </div>
      ) : (
        <div className="space-y-3">
          {historyMessages.slice().reverse().map((msg) => (
            <div key={msg.id} className="bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-4">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <p className="font-medium text-gray-900 dark:text-white mb-1">{msg.question}</p>
                  {msg.response && (
                    <div className="flex flex-wrap gap-2 text-sm">
                      <span className="px-2 py-1 bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 rounded">
                        {(msg.response.confidence * 100).toFixed(0)}% confidence
                      </span>
                      {msg.response.tables_used.map((t: string) => (
                        <span key={t} className="px-2 py-1 bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded">
                          {t}
                        </span>
                      ))}
                      {msg.response.execution_result && (
                        <span className={`px-2 py-1 rounded ${msg.response.execution_result.success ? 'bg-green-100 dark:bg-green-900 text-green-700 dark:text-green-300' : 'bg-red-100 dark:bg-red-900 text-red-700 dark:text-red-300'}`}>
                          {msg.response.execution_result.success ? '✓ Executed' : '✗ Failed'}
                        </span>
                      )}
                    </div>
                  )}
                  {msg.type === 'clarification' && (
                    <p className="text-yellow-700 dark:text-yellow-300 text-sm mt-1">❓ {msg.response?.clarification_question}</p>
                  )}
                  {msg.type === 'error' && (
                    <p className="text-red-700 dark:text-red-300 text-sm mt-1">Error: {msg.error}</p>
                  )}
                </div>
                {msg.response?.sql && (
                  <button
                    onClick={() => navigator.clipboard.writeText(msg.response!.sql!)}
                    className="btn btn-secondary text-xs whitespace-nowrap"
                  >
                    Copy SQL
                  </button>
                )}
              </div>
              {msg.response?.sql && (
                <pre className="code-block text-left mt-3">
                  <code>{msg.response.sql}</code>
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default App